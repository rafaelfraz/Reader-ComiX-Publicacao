"""EPUB parsing, layout, text selection and rendering (Qt)."""

from bisect import bisect_right
from collections import OrderedDict
from pathlib import Path
from urllib.parse import urlsplit, unquote, quote
from xml.etree import ElementTree
from html.parser import HTMLParser
from zipfile import ZipFile
import hashlib
import html
import posixpath
import re

from PySide6.QtCore import Qt, QBuffer, QIODevice, QPointF, QRectF, QSizeF, QUrl
from PySide6.QtGui import (QColor, QFont, QImage, QImageReader, QPainter, QPalette,
                           QPixmap, QPolygonF, QTextCharFormat, QTextCursor,
                           QTextDocument, QAbstractTextDocumentLayout, QTextFormat)
from ..reading.appearance import (READING_FONTS, READING_SIZES, READING_THEMES,
                                  READING_MARGINS, READING_ALIGNMENTS,
                                  reading_colors, reading_font_family, script_fallback_family,
                                  merge_text_rectangles)
from ..reading.languages import (script_profile, script_spans, safe_language_tag,
                                 safe_text_direction, first_strong_direction, adapted_ink)
from ..reading.paper import capture_backgrounds, recolor_paper



class EpubFixedLayout(Exception):
    pass


class ReadingCancelled(Exception):
    pass


class EpubSelection:
    """Seleção de texto independente do mecanismo de PDF."""
    def __init__(self, text='', rectangles=(), start=0, end=0, chapter=0):
        self.value = text
        self.boxes = list(rectangles)
        self.start, self.end, self.chapter = start, end, chapter

    def text(self):
        return self.value

    def isValid(self):
        return bool(self.value and self.boxes)

    def bounds(self):
        return [QPolygonF(rect) for rect in self.boxes]

    def rectangles(self):
        return self.boxes


def epub_xml(data):
    # Não expande entidades definidas pelo livro nem consulta DTDs externos.
    if re.search(br'<!ENTITY', data, re.I):
        raise ValueError('O livro contém entidades XML não suportadas.')
    return ElementTree.fromstring(data)


def epub_local(base, reference):
    """Resolve somente recursos internos, sem extrair o ZIP para o disco."""
    url = urlsplit(reference)
    if url.scheme or url.netloc or '\\' in reference:
        return None
    raw = unquote(url.path)
    path = posixpath.normpath(posixpath.join(posixpath.dirname(base), raw)) if raw else base
    if path.startswith(('/', '../')) or path == '..' or '\x00' in path:
        return None
    return path


class EpubPackage:
    def __init__(self, path):
        self.archive = ZipFile(path)
        self.warnings = set()
        self.images = OrderedDict()
        try:
            entries = self.archive.infolist()
            if len(entries) > 20000 or sum(e.file_size for e in entries) > 512 * 1024 * 1024:
                raise ValueError('O livro excede o limite de tamanho suportado (512 MB).')
            self.names = {e.filename for e in entries if not e.is_dir()}
            if len(self.names) != sum(not e.is_dir() for e in entries):
                raise ValueError('O livro contém nomes de recursos duplicados.')
            if self.read('mimetype').strip() != b'application/epub+zip':
                raise ValueError('O arquivo não é um EPUB válido.')
            root = epub_xml(self.read('META-INF/container.xml'))
            roots = [e for e in root.iter() if e.tag.split('}')[-1] == 'rootfile']
            if not roots:
                raise ValueError('O índice do livro não foi encontrado.')
            self.opf = roots[0].get('full-path', '')
            root = epub_xml(self.read(self.opf))
            self.manifest = {}
            self.spine = []
            self.cover = None
            self.title = Path(path).stem
            fixed = False
            for e in root.iter():
                tag = e.tag.split('}')[-1]
                if tag == 'title' and e.text:
                    self.title = e.text.strip()
                elif tag == 'meta' and e.get('property') == 'rendition:layout' and (e.text or '').strip() == 'pre-paginated':
                    fixed = True
                elif tag == 'item':
                    resource = epub_local(self.opf, e.get('href', ''))
                    if resource:
                        self.manifest[e.get('id')] = (resource, e.get('media-type', ''), e.get('properties', ''))
                        if 'cover-image' in e.get('properties', '').split():
                            self.cover = resource
            if fixed or any('rendition:layout-pre-paginated' in e.get('properties', '').split()
                            for e in root.iter() if e.tag.split('}')[-1] == 'itemref'):
                raise EpubFixedLayout()
            for e in root.iter():
                if e.tag.split('}')[-1] == 'meta' and e.get('name') == 'cover':
                    self.cover = self.manifest.get(e.get('content'), (self.cover,))[0]
            auxiliary = []
            for e in root.iter():
                if e.tag.split('}')[-1] != 'itemref':
                    continue
                item = self.manifest.get(e.get('idref'))
                if not item or item[1] not in ('application/xhtml+xml', 'text/html'):
                    raise ValueError('O livro contém um capítulo ausente ou em formato não suportado.')
                (auxiliary if e.get('linear') == 'no' else self.spine).append(item[0])
            self.spine += [p for p in auxiliary if p not in self.spine]
            if not self.spine or len(self.spine) > 3000:
                raise ValueError('O livro não contém capítulos válidos ou excede 3.000 capítulos.')
            # Notas referenciadas fora do spine também permanecem acessíveis.
            self.html_names = {p for p, mime, props in self.manifest.values()
                               if mime in ('application/xhtml+xml', 'text/html')}
            if 'META-INF/encryption.xml' in self.names:
                encryption = epub_xml(self.read('META-INF/encryption.xml'))
                methods = [e.get('Algorithm', '') for e in encryption.iter()
                           if e.tag.split('}')[-1] == 'EncryptionMethod']
                font_algorithms = {'http://www.idpf.org/2008/embedding', 'http://ns.adobe.com/pdf/enc#RC'}
                if any(method not in font_algorithms for method in methods):
                    raise ValueError('Este livro possui proteção DRM não suportada.')
        except Exception:
            self.archive.close()
            raise

    def read(self, name, limit=32 * 1024 * 1024):
        if name not in self.names:
            raise ValueError('Recurso do livro não encontrado: ' + name)
        info = self.archive.getinfo(name)
        if info.file_size > limit or info.flag_bits & 1:
            raise ValueError('Recurso muito grande ou protegido: ' + name)
        return self.archive.read(info)

    def image(self, name):
        if name in self.images:
            self.images.move_to_end(name)
            return self.images[name]
        image = QImage()
        try:
            data = self.read(name)
            if name.lower().endswith('.svg'):
                root = epub_xml(data)
                for parent in root.iter():
                    for child in list(parent):
                        if child.tag.split('}')[-1] in ('script', 'foreignObject', 'image'):
                            parent.remove(child)
                    for attr, value in list(parent.attrib.items()):
                        if attr.split('}')[-1].lower().startswith('on') or 'url(' in value.lower() or (
                                attr.split('}')[-1] == 'href' and not value.startswith('#')):
                            del parent.attrib[attr]
                data = ElementTree.tostring(root)
            buffer = QBuffer()
            buffer.setData(data)
            buffer.open(QIODevice.OpenModeFlag.ReadOnly)
            decoder = QImageReader(buffer)
            size = decoder.size()
            if size.isValid() and size.width() * size.height() <= 40_000_000:
                if size.width() > 1400 or size.height() > 1800:
                    decoder.setScaledSize(size.scaled(1400, 1800, Qt.AspectRatioMode.KeepAspectRatio))
                image = decoder.read()
            buffer.close()
        except (ValueError, OSError, ElementTree.ParseError):
            pass
        if image.isNull():
            self.warnings.add('Uma ou mais imagens não puderam ser exibidas.')
        self.images[name] = image
        while len(self.images) > 8:
            self.images.popitem(last=False)
        return image

    def close(self):
        self.images.clear()
        self.archive.close()


def epub_css(value):
    # Só estilos de apresentação. Recursos externos e CSS ativo são descartados.
    value = re.sub(r'/\*.*?\*/', '', value, flags=re.S)
    value = re.sub(r'@[^;{}]+;', '', value)
    allowed = {'font-family', 'font-size', 'font-weight', 'font-style', 'text-align',
               'text-decoration', 'text-indent', 'margin-top', 'margin-bottom',
               'margin-left', 'margin-right', 'white-space', 'vertical-align',
               'border', 'border-collapse', 'padding', 'list-style-type',
               'page-break-before', 'page-break-after', 'color', 'background-color'}
    rules = []
    for selector, declarations in re.findall(r'([^{}]+)\{([^{}]*)\}', value):
        if '@' in selector or len(selector) > 500:
            continue
        safe = []
        for declaration in declarations.split(';'):
            key, separator, val = declaration.partition(':')
            key = key.strip().lower()
            val = val.strip()
            if not separator or key not in allowed or re.search(r'url\s*\(|expression|[<>]', val, re.I):
                continue
            if key in ('color', 'background-color'):
                # Keep authored colours, but reject CSS functions/URLs/variables.
                # QTextDocument supports a conservative subset of CSS colours.
                valid = (re.fullmatch(r'#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?', val)
                         or re.fullmatch(r'rgb\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*\)', val)
                         or val.lower() in ('black','white','red','blue','green','gray',
                                             'grey','yellow','purple','orange','navy',
                                             'maroon','teal','olive','silver','aqua','fuchsia'))
                if not valid:
                    continue
            safe.append(key + ':' + val)
        if safe:
            rules.append(selector.strip() + '{' + ';'.join(safe) + '}')
    return '\n'.join(rules)


class EpubHtml(HTMLParser):
    allowed = {'p', 'div', 'span', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'b', 'strong',
               'i', 'em', 'u', 's', 'sub', 'sup', 'blockquote', 'pre', 'code', 'br',
               'hr', 'ul', 'ol', 'li', 'dl', 'dt', 'dd', 'table', 'thead', 'tbody',
               'tfoot', 'tr', 'td', 'th', 'a', 'img'}
    mapped = {'section': 'div', 'article': 'div', 'aside': 'div', 'nav': 'div',
              'figure': 'div', 'figcaption': 'p', 'header': 'div', 'footer': 'div'}
    def __init__(self, package, chapter):
        super().__init__(convert_charrefs=True)
        self.package, self.chapter = package, chapter
        self.output, self.styles, self.links, self.plain = [], [], [], []
        self.document_dir = None
        self.document_lang = None
        self.hidden = []
        self.style = False
        self.head = False
        self.body = False

    def handle_starttag(self, tag, attributes):
        tag = tag.lower().split(':')[-1]
        attrs = dict(attributes)
        if tag in ('script', 'iframe', 'object', 'audio', 'video'):
            self.hidden.append(tag)
            return
        if self.hidden:
            return
        if tag == 'html':
            self.document_dir = safe_text_direction(attrs.get('dir')) or self.document_dir
            self.document_lang = safe_language_tag(attrs.get('lang') or attrs.get('xml:lang')) or self.document_lang
            return
        if tag == 'head':
            self.head = True
            return
        if tag == 'body':
            self.body = True
            self.document_dir = safe_text_direction(attrs.get('dir')) or self.document_dir
            self.document_lang = safe_language_tag(attrs.get('lang') or attrs.get('xml:lang')) or self.document_lang
            return
        if tag == 'style':
            self.style = True
            return
        if tag == 'link' and 'stylesheet' in attrs.get('rel', '').split():
            name = epub_local(self.chapter, attrs.get('href', ''))
            if name and name in self.package.names:
                self.styles.append(self.package.read(name, 2 * 1024 * 1024).decode('utf-8-sig', errors='replace'))
            return
        if self.head or not self.body:
            return
        if tag == 'image':  # Capas SVG que envolvem uma imagem raster.
            tag = 'img'
            attrs['src'] = attrs.get('xlink:href', attrs.get('href', ''))
        tag = self.mapped.get(tag, tag)
        if tag not in self.allowed:
            return
        safe = {}
        for key in ('class', 'id', 'title', 'align', 'colspan', 'rowspan', 'start'):
            if attrs.get(key):
                safe[key] = attrs[key]
        direction = safe_text_direction(attrs.get('dir'))
        language = safe_language_tag(attrs.get('lang') or attrs.get('xml:lang'))
        if direction: safe['dir'] = direction
        if language: safe['lang'] = language
        if 'style' in attrs:
            rule = epub_css('x{' + attrs['style'] + '}')
            if rule:
                safe['style'] = rule[rule.index('{') + 1:-1]
        if tag == 'a':
            if attrs.get('id') or attrs.get('name'):
                safe['name'] = attrs.get('id', attrs.get('name'))
            reference = attrs.get('href', '')
            name = epub_local(self.chapter, reference)
            if reference and name:
                safe['href'] = 'cmxepub:/' + quote(name, safe='/')
                fragment = urlsplit(reference).fragment
                if fragment:
                    safe['href'] += '#' + fragment
                if name in self.package.html_names:
                    self.links.append(name)
        elif attrs.get('id'):
            self.output.append('<a name="' + html.escape(attrs['id'], quote=True) + '"></a>')
        if tag == 'img':
            name = epub_local(self.chapter, attrs.get('src', ''))
            image = self.package.image(name) if name else QImage()
            if image.isNull():
                self.output.append('<p>[' + html.escape(attrs.get('alt') or 'Imagem indisponível') + ']</p>')
                return
            width, height = image.width(), image.height()
            # Respeita proporções; ilustrações nunca ultrapassam a área útil.
            for key in ('width', 'height'):
                if re.fullmatch(r'\d+(?:\.\d+)?(?:px)?', attrs.get(key, '')):
                    requested = float(attrs[key].removesuffix('px'))
                    if key == 'width' and requested > 0:
                        height *= requested / width
                        width = requested
                    elif key == 'height' and requested > 0:
                        width *= requested / height
                        height = requested
            factor = min(1.0, 515 / width, 730 / height)
            safe.update(src='cmxepub:/' + quote(name, safe='/'), width=str(max(1, round(width * factor))),
                        height=str(max(1, round(height * factor))), alt=attrs.get('alt', ''))
        self.output.append('<' + tag + ''.join(' ' + key + '="' + html.escape(value, quote=True) + '"'
                                              for key, value in safe.items()) + '>')

    def handle_endtag(self, tag):
        tag = tag.lower().split(':')[-1]
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == 'style':
            self.style = False
            return
        if tag == 'head':
            self.head = False
            return
        if tag == 'body':
            self.body = False
            return
        tag = self.mapped.get(tag, tag)
        if self.body and tag in self.allowed and tag not in ('img', 'hr', 'br'):
            self.output.append('</' + tag + '>')

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower().split(':')[-1]
        self.handle_starttag(tag, attrs)
        if tag not in ('img', 'image', 'br', 'hr', 'link', 'meta'):
            self.handle_endtag(tag)

    def handle_data(self, data):
        if self.hidden:
            return
        if self.style:
            self.styles.append(data)
        elif self.body and not self.head:
            self.output.append(html.escape(data))
            self.plain.append(data)


class EpubTextDocument(QTextDocument):
    def __init__(self, package):
        super().__init__()
        self.package = package
        self.setUndoRedoEnabled(False)

    def loadResource(self, kind, url):
        if kind == QTextDocument.ResourceType.ImageResource and url.scheme() == 'cmxepub':
            return self.package.image(unquote(url.path().lstrip('/')))
        # Não delega ao carregador padrão: nenhum acesso à rede ou a arquivos locais.
        return None


class EpubBook:
    """EPUB direto: XHTML → texto estruturado Qt, sem PDF intermediário.

    O contrato geométrico é compartilhado com PdfBook para conservar controles,
    seleção, filtros e desenho. O texto e a localização não dependem do raster.
    """
    PAGE = QSizeF(595, 842)
    def __init__(self, path, progress=None, typography=None):
        self.typography = typography
        self.theme, self.margin, self.alignment = 'auto', 'medium', 'original'
        self.colors = reading_colors(self.theme)
        self.package = EpubPackage(path)
        self.document = self  # Interface de seleção/geometria, não QPdfDocument.
        self.chapters, self.offsets, self.cache = [], [], OrderedDict()
        self.total = 0
        self.search_cache = None
        try:
            pending = list(self.package.spine)
            seen = set(pending)
            for href in pending:
                if progress:
                    progress(len(self.chapters), len(pending))
                if len(pending) > 3000:
                    raise ValueError('O livro excede 3.000 capítulos.')
                data = self.package.read(href, 8 * 1024 * 1024)
                parser = EpubHtml(self.package, href)
                # XHTML usa UTF-8 por padrão, respeitando a declaração XML quando presente.
                encoding = re.search(br'<\?xml[^>]*encoding=[\'"]([^\'"]+)', data[:300])
                encoding = encoding.group(1).decode('ascii') if encoding else 'utf-8-sig'
                parser.feed(data.decode(encoding, errors='replace'))
                parser.close()
                for target in parser.links:
                    if target not in seen:
                        pending.append(target)
                        seen.add(target)
                content = ''.join(parser.output)
                title = re.search(r'<h[1-6][^>]*>(.*?)</h[1-6]>', content, re.S | re.I)
                title = html.unescape(re.sub('<[^>]+>', '', title.group(1))).strip() if title else Path(href).stem
                self.chapters.append({'href': href, 'html': content, 'css': epub_css('\n'.join(parser.styles)),
                                      'title': title, 'scripts': script_profile(''.join(parser.plain)),
                                      'document_dir': parser.document_dir, 'document_lang': parser.document_lang})
                self.offsets.append(self.total)
                doc = self.chapter(len(self.chapters) - 1)
                count = max(1, doc.pageCount())
                self.chapters[-1]['count'] = count
                self.total += count
                if self.total > 10000:
                    raise ValueError('O livro excede 10.000 páginas de leitura.')
            self.pages = range(self.total)
            self.by_href = {c['href']: i for i, c in enumerate(self.chapters)}
        except Exception:
            self.close()
            raise

    def _layout_document(self, index, *, count_only=False):
        entry = self.chapters[index]
        doc = EpubTextDocument(self.package)
        if count_only:
            doc.setLayoutEnabled(False)
        doc.setDefaultFont(QFont('Arial', 12))
        doc.setDocumentMargin(40)
        doc.setPageSize(self.PAGE)
        doc.setDefaultStyleSheet('p {margin-top:0;margin-bottom:10px;}'
                                'h1 {font-size:24pt;} h2 {font-size:19pt;} h3 {font-size:15pt;}'
                                'img {vertical-align:middle;}' + entry['css'])
        root_attrs = ''.join(' ' + key + '="' + html.escape(value, quote=True) + '"'
                             for key, value in (('dir', entry.get('document_dir')),
                                                ('lang', entry.get('document_lang'))) if value)
        doc.setHtml('<html><body' + root_attrs + '>' + entry['html'] + '</body></html>')
        self.apply_auto_direction(doc)
        # PDF pagination discards this document after pageCount(). Keep all
        # geometry passes, but defer brushes and source colors to chapter().
        if not count_only:
            self.capture_source_ink(doc)
            capture_backgrounds(doc)
        frame = doc.rootFrame().frameFormat()
        frame.setLeftMargin(READING_MARGINS[self.margin][1])
        frame.setRightMargin(READING_MARGINS[self.margin][1])
        doc.rootFrame().setFrameFormat(frame)
        if self.typography:
            self.format_document(doc, entry.get('scripts'))
        self.fit_images(doc)
        self.align_document(doc)
        if not count_only:
            self.color_document(doc)
            recolor_paper(doc, self.colors[0])
        if count_only:
            doc.setLayoutEnabled(True)
        doc.documentLayout().documentSize()  # Finaliza a paginação antes da indexação.
        return doc

    def chapter(self, index):
        if index in self.cache:
            self.cache.move_to_end(index)
            return self.cache[index]
        doc = self._layout_document(index)
        lines = []
        anchors = {}
        block = doc.begin()
        while block.isValid():
            layout = block.layout()
            origin = doc.documentLayout().blockBoundingRect(block).topLeft()
            for n in range(layout.lineCount()):
                line = layout.lineAt(n)
                rect = line.rect().translated(origin)
                start = block.position() + line.textStart()
                lines.append((start, start + line.textLength(), rect, block.position(), n))
            fragment = block.begin()
            while not fragment.atEnd():
                f = fragment.fragment()
                if f.isValid():
                    for name in f.charFormat().anchorNames():
                        anchors[name] = f.position()
                fragment += 1
            block = block.next()
        doc.cmx_lines, doc.cmx_anchors = lines, anchors
        doc.cmx_positions = [line[0] for line in lines]
        doc.cmx_page_lines = {}
        for line in lines:
            page = int(line[2].center().y() // self.PAGE.height())
            doc.cmx_page_lines.setdefault(page, []).append(line)
        self.cache[index] = doc
        while len(self.cache) > 3:
            self.cache.popitem(last=False)
        return doc

    def align_document(self, doc):
        flag = READING_ALIGNMENTS[self.alignment][1]
        if flag is None:
            return
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        block = doc.begin()
        while block.isValid():
            # Retain image-only layout, paragraph spacing, lists and text anchors.
            if block.text().replace('\ufffc', '').strip():
                fmt = block.blockFormat()
                fmt.setAlignment(flag)
                cursor.setPosition(block.position())
                cursor.setBlockFormat(fmt)
            block = block.next()
        cursor.endEditBlock()

    @staticmethod
    def apply_auto_direction(doc):
        """Right-align Arabic/Hebrew paragraphs without overriding explicit dir.

        XHTML direction attributes remain authoritative.  For unlabelled blocks,
        only RTL is added; LTR stays at Qt's native default.
        """
        edits = []
        block = doc.begin()
        while block.isValid():
            fmt = block.blockFormat()
            if (not fmt.hasProperty(QTextFormat.Property.LayoutDirection)
                    and first_strong_direction(block.text()) == 'rtl'):
                fmt.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                edits.append((block.position(), fmt))
            block = block.next()
        if edits:
            cursor = QTextCursor(doc)
            cursor.beginEditBlock()
            for position, fmt in edits:
                cursor.setPosition(position)
                cursor.setBlockFormat(fmt)
            cursor.endEditBlock()

    @staticmethod
    def capture_source_ink(doc):
        """Capture original EPUB colours once; theme toggles must not accumulate edits."""
        spans = []
        block = doc.begin()
        while block.isValid():
            fragment = block.begin()
            while not fragment.atEnd():
                part = fragment.fragment()
                if part.isValid() and not part.charFormat().isImageFormat():
                    fmt = part.charFormat()
                    authored = fmt.hasProperty(QTextFormat.Property.ForegroundBrush)
                    original = fmt.foreground().color().name() if authored else None
                    spans.append((part.position(), part.length(), original, bool(fmt.anchorHref())))
                fragment += 1
            block = block.next()
        doc.cmx_source_ink = spans

    def color_document(self, doc):
        # Keep the source ink independent of past themes; preserve all authored
        # colours except exact black/white in the black-background text mode.
        if not hasattr(doc, 'cmx_source_ink'):
            self.capture_source_ink(doc)
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        for start, length, original, is_link in doc.cmx_source_ink:
            color = adapted_ink(original, self.colors[0], self.colors[1],
                                self.colors[2], is_link=is_link)
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            cursor.setPosition(start)
            cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(fmt)
        cursor.endEditBlock()

    def set_theme(self, theme):
        if theme not in READING_THEMES:
            raise ValueError('Tema de leitura inválido.')
        colors = reading_colors(theme)
        self.theme = theme
        if colors == self.colors:
            return False
        self.colors = colors
        for doc in self.cache.values():
            self.color_document(doc)
            recolor_paper(doc, self.colors[0])
        return True

    def fit_images(self, doc):
        # Constrain illustrations to the narrower text area without changing text anchors.
        width = self.PAGE.width() - 2 * READING_MARGINS[self.margin][1]
        edits = []
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                f = it.fragment()
                if f.isValid() and f.charFormat().isImageFormat():
                    fmt = f.charFormat().toImageFormat()
                    if fmt.width() > width:
                        fmt.setHeight(fmt.height() * width / fmt.width())
                        fmt.setWidth(width)
                        edits.append((f.position(), f.length(), fmt))
                it += 1
            block = block.next()
        for start, length, fmt in edits:
            cursor = QTextCursor(doc)
            cursor.setPosition(start)
            cursor.setPosition(start+length, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(fmt)

    def format_document(self, doc, profile=None):
        # Work from original fragment formats every time; never compound scaling.
        # Text positions/anchors remain unchanged by format-only cursor edits.
        family, size = self.typography
        actual = reading_font_family(family, fallback=True)
        if not actual:
            raise ValueError(f'A fonte {family} não está instalada neste computador.')
        fragments, weights = [], {}
        contextual_fallbacks = []
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                if fragment.isValid():
                    fmt = fragment.charFormat()
                    if not fmt.isImageFormat():
                        point_size = fmt.font().pointSizeF()
                        if point_size <= 0:
                            point_size = doc.defaultFont().pointSizeF()
                        fragments.append((fragment.position(), fragment.length(), point_size))
                        for relative, length, script in script_spans(fragment.text(), profile):
                            substitute = script_fallback_family(script, actual)
                            if substitute:
                                contextual_fallbacks.append((fragment.position() + relative,
                                                             length, substitute))
                        if block.blockFormat().headingLevel() == 0:
                            weights[point_size] = weights.get(point_size, 0) + fragment.length()
                it += 1
            block = block.next()
        base = max(weights, key=weights.get) if weights else 12.0
        doc.setDefaultFont(QFont(actual, size))
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        for position, length, original_size in fragments:
            fmt = QTextCharFormat()
            fmt.setFontFamilies([actual])
            fmt.setFontPointSize(size * max(0.65, min(3.0, original_size / base)))
            cursor.setPosition(position)
            cursor.setPosition(position + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(fmt)
        # Font fallback is applied only to non-Latin script runs that the chosen
        # font cannot cover. All cursor positions are UTF-16, including emoji.
        for position, length, substitute in contextual_fallbacks:
            fmt = QTextCharFormat()
            fmt.setFontFamilies([substitute])
            cursor.setPosition(position)
            cursor.setPosition(position + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(fmt)
        cursor.endEditBlock()

    def _reflow_count(self, index):
        return max(1, self.chapter(index).pageCount())

    def reflow(self, typography, progress=None, margin=None, alignment=None):
        margin = self.margin if margin is None else margin
        alignment = self.alignment if alignment is None else alignment
        if alignment not in READING_ALIGNMENTS:
            raise ValueError('Alinhamento inválido.')
        if margin not in READING_MARGINS:
            raise ValueError('Margem de leitura inválida.')
        if typography is not None and (typography[0] not in READING_FONTS or typography[1] not in READING_SIZES):
            raise ValueError('Escolha uma fonte e um tamanho disponíveis no painel Aparência.')
        old = (self.typography, self.margin, self.alignment, self.offsets, self.total, self.pages,
               [c['count'] for c in self.chapters], self.cache, self.search_cache)
        self.typography, self.margin, self.alignment, self.offsets, self.total = typography, margin, alignment, [], 0
        self.cache, self.search_cache = OrderedDict(), None
        try:
            for index, entry in enumerate(self.chapters):
                if progress:
                    progress(index, len(self.chapters))
                self.offsets.append(self.total)
                entry['count'] = self._reflow_count(index)
                self.total += entry['count']
                if self.total > 10000:
                    raise ValueError('Esta configuração excede 10.000 páginas. Escolha um tamanho menor.')
            self.pages = range(self.total)
        except Exception:
            (self.typography, self.margin, self.alignment, self.offsets, self.total, self.pages,
             counts, self.cache, self.search_cache) = old
            for entry, count in zip(self.chapters, counts):
                entry['count'] = count
            raise

    def range_text(self, chapter, start, end):
        doc = self.chapter(chapter)
        cursor = QTextCursor(doc)
        cursor.setPosition(max(0, min(start, doc.characterCount()-1)))
        cursor.setPosition(max(0, min(end, doc.characterCount()-1)), QTextCursor.MoveMode.KeepAnchor)
        return cursor.selectedText().replace('\u2029', '\n')

    def range_anchor(self, chapter, start, end):
        doc = self.chapter(chapter)
        if not hasattr(doc, 'cmx_digest'):
            doc.cmx_digest = hashlib.sha256(doc.toPlainText().encode('utf-8')).hexdigest()
        return {'href': self.chapters[chapter]['href'], 'position': start, 'end': end,
                'quote': self.range_text(chapter, start, end),
                'prefix': self.range_text(chapter, max(0,start-64), start),
                'suffix': self.range_text(chapter, end, end+64), 'digest': doc.cmx_digest}

    def resolve_anchor(self, anchor):
        if not isinstance(anchor, dict):
            return None
        chapter = self.by_href.get(anchor.get('href'))
        if chapter is None:
            return None
        doc = self.chapter(chapter)
        try:
            start = int(anchor.get('position', 0))
            end = int(anchor.get('end', start+1))
        except (ValueError, TypeError):
            return None
        valid = 0 <= start < end <= doc.characterCount()-1
        # v08.2–v08.4 anchors did not record text context. Upgrade valid ranges.
        if 'end' not in anchor or 'digest' not in anchor:
            return (chapter, start, end) if valid else None
        quote_text = anchor.get('quote', '')
        current = self.range_anchor(chapter, start, end) if valid else None
        if current and current['digest'] == anchor['digest'] and current['quote'] == quote_text:
            return chapter, start, end
        if not quote_text:
            return None
        candidates = []
        for a, b, _ in self.matches(chapter, quote_text):
            if self.range_text(chapter, a, b) != quote_text:
                continue
            score = int(bool(anchor.get('prefix')) and self.range_text(chapter,max(0,a-64),a)==anchor['prefix'])
            score += int(bool(anchor.get('suffix')) and self.range_text(chapter,b,b+64)==anchor['suffix'])
            candidates.append((score,a,b))
        if len(candidates) == 1:
            return chapter, candidates[0][1], candidates[0][2]
        candidates.sort(reverse=True)
        if candidates and candidates[0][0] > 0 and candidates[0][0] > candidates[1][0]:
            return chapter, candidates[0][1], candidates[0][2]
        return None  # An ambiguous or missing passage is kept without a guessed overlay.

    def anchor_boxes(self, anchor):
        resolved = self.resolve_anchor(anchor)
        if resolved is None:
            return {}
        chapter, start, end = resolved
        first, last = self.page_for_position(chapter, start), self.page_for_position(chapter, end - 1)
        return {p: [[r.x(), r.y(), r.width(), r.height()] for r in
                    self.rectangles(chapter, start, end, p - self.offsets[chapter])]
                for p in range(first, last + 1)}

    def old_range_anchor(self, page, text, rectangles):
        if not text:
            return self.location(page)
        chapter, local = self.split_page(page)
        candidates = [(a, b) for a, b, _ in self.matches(chapter, text)
                      if self.page_for_position(chapter, a) <= page <= self.page_for_position(chapter, max(a, b-1))]
        if not candidates:
            return {}  # Keep the record, never guess an unrelated occurrence.
        target = QRectF(*rectangles[0]).center() if rectangles else QPointF(0, 0)
        def distance(pair):
            boxes = self.rectangles(chapter, *pair, local)
            return min(((r.center() - target).manhattanLength() for r in boxes), default=1e9)
        start, end = min(candidates, key=distance)
        return self.range_anchor(chapter, start, end)

    def split_page(self, page):
        page = max(0, min(self.total - 1, page))
        chapter = max(0, bisect_right(self.offsets, page) - 1)
        return chapter, page - self.offsets[chapter]

    def pagePointSize(self, index):
        return QSizeF(self.PAGE)

    def page_size(self, index):
        return 1190, 1684

    def pixmap(self, index):
        chapter, page = self.split_page(index)
        doc = self.chapter(chapter)
        pix = QPixmap(*self.page_size(index))
        pix.fill(QColor(self.colors[0]))
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.scale(2, 2)
        painter.translate(0, -page * self.PAGE.height())
        context = QAbstractTextDocumentLayout.PaintContext()
        context.palette.setColor(QPalette.ColorRole.Text, QColor(self.colors[1]))
        context.palette.setColor(QPalette.ColorRole.Base, QColor(self.colors[0]))
        context.clip = QRectF(0, page * self.PAGE.height(), self.PAGE.width(), self.PAGE.height())
        painter.setClipRect(context.clip)
        doc.documentLayout().draw(painter, context)
        painter.end()
        return pix

    def page_lines(self, chapter, page):
        return self.chapter(chapter).cmx_page_lines.get(page, [])

    def text(self, index):
        chapter, page = self.split_page(index)
        lines = self.page_lines(chapter, page)
        if not lines:
            return ''
        cursor = QTextCursor(self.chapter(chapter))
        cursor.setPosition(lines[0][0])
        cursor.setPosition(lines[-1][1], QTextCursor.MoveMode.KeepAnchor)
        return cursor.selectedText().replace('\u2029', '\n')

    def rectangles(self, chapter, start, end, page):
        doc = self.chapter(chapter)
        rects = []
        top = page * self.PAGE.height()
        for a, b, bounds, block_position, n in self.page_lines(chapter, page):
            if end <= a or start >= b:
                continue
            block = doc.findBlock(block_position)
            line = block.layout().lineAt(n)
            left = line.cursorToX(max(start, a) - block_position)[0]
            right = line.cursorToX(min(end, b) - block_position)[0]
            origin = doc.documentLayout().blockBoundingRect(block).topLeft()
            rects.append(QRectF(origin.x() + min(left, right), bounds.y() - top,
                                max(1, abs(right - left)), bounds.height()))
        return merge_text_rectangles(rects)

    def getSelection(self, index, start, end):
        chapter, page = self.split_page(index)
        doc = self.chapter(chapter)
        top = QPointF(0, page * self.PAGE.height())
        a = doc.documentLayout().hitTest(start + top, Qt.HitTestAccuracy.FuzzyHit)
        b = doc.documentLayout().hitTest(end + top, Qt.HitTestAccuracy.FuzzyHit)
        lines = self.page_lines(chapter, page)
        if not lines:
            return EpubSelection()
        a, b = sorted((max(lines[0][0], min(lines[-1][1], a)), max(lines[0][0], min(lines[-1][1], b))))
        cursor = QTextCursor(doc)
        cursor.setPosition(a)
        cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
        return EpubSelection(cursor.selectedText().replace('\u2029', '\n'),
                             self.rectangles(chapter, a, b, page), a, b, chapter)

    def matches(self, chapter, query):
        key = (chapter, query)
        if self.search_cache and self.search_cache[0] == key:
            return self.search_cache[1]
        doc = self.chapter(chapter)
        text = doc.toPlainText()
        words = query.split()
        if not words:
            return []
        pattern = re.compile(r'\s+'.join(re.escape(w) for w in words), re.I)
        found = []
        # Python conta caracteres; Qt conta unidades UTF-16 (emoji ocupa duas).
        offsets = [0]
        for char in text:
            offsets.append(offsets[-1] + (2 if ord(char) > 0xffff else 1))
        for match in pattern.finditer(text):
            found.append((offsets[match.start()], offsets[match.end()], match.group()))
        self.search_cache = (key, found)
        return found

    def search_page(self, page, query):
        chapter, local_page = self.split_page(page)
        found = []
        for start, end, text in self.matches(chapter, query):
            if self.page_for_position(chapter, start) != page:
                continue
            rects = self.rectangles(chapter, start, end, local_page)
            if rects:
                hit = EpubSelection(text, rects, start, end, chapter)
                last = self.page_for_position(chapter, max(start, end - 1))
                hit.page_rectangles = {p: self.rectangles(chapter, start, end, p-self.offsets[chapter])
                                       for p in range(page, last + 1)}
                found.append(hit)
        return found

    def locate_quote(self, quote_text):
        result = None
        for chapter in range(len(self.chapters)):
            for start, end, text in self.matches(chapter, quote_text):
                if result is not None:
                    return None  # Não associa automaticamente trechos ambíguos.
                result = (chapter, start, end)
        return result

    def page_for_position(self, chapter, position):
        doc = self.chapter(chapter)
        line = None
        if doc.cmx_lines:
            index = max(0, bisect_right(doc.cmx_positions, position) - 1)
            if position >= doc.cmx_lines[index][1] and index + 1 < len(doc.cmx_lines):
                index += 1
            line = doc.cmx_lines[index]
        local = min(self.chapters[chapter]['count'] - 1, int(line[2].center().y() // self.PAGE.height())) if line else 0
        return self.offsets[chapter] + local

    def location(self, page, fraction=0.0):
        chapter, local = self.split_page(page)
        doc = self.chapter(chapter)
        y = (local + fraction) * self.PAGE.height()
        candidates = [line for line in doc.cmx_lines if line[2].bottom() >= y]
        position = candidates[0][0] if candidates else max(0, doc.characterCount() - 1)
        cursor = QTextCursor(doc)
        cursor.setPosition(position)
        cursor.setPosition(min(position + 100, doc.characterCount() - 1), QTextCursor.MoveMode.KeepAnchor)
        block = doc.findBlock(position)
        return {'href': self.chapters[chapter]['href'], 'position': position,
                'block': block.blockNumber(), 'offset': position - block.position(),
                'quote': cursor.selectedText().replace('\u2029', '\n'), 'fraction': fraction}

    def resolve_location(self, location):
        chapter = self.by_href.get(location.get('href'))
        if chapter is None:
            return None
        doc = self.chapter(chapter)
        position = max(0, min(int(location.get('position', 0)), doc.characterCount() - 1))
        if location.get('quote'):
            matches = self.matches(chapter, location['quote'])
            if len(matches) == 1:
                position = matches[0][0]
        return self.page_for_position(chapter, position)

    def link_at(self, index, point):
        chapter, page = self.split_page(index)
        doc = self.chapter(chapter)
        url = QUrl(doc.documentLayout().anchorAt(point + QPointF(0, page * self.PAGE.height())))
        if url.scheme() != 'cmxepub':
            return None
        target = self.by_href.get(unquote(url.path().lstrip('/')))
        if target is None:
            return None
        position = self.chapter(target).cmx_anchors.get(url.fragment(), 0)
        return self.page_for_position(target, position)

    def close(self):
        self.cache.clear()
        self.package.close()
