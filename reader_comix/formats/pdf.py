"""PDF rendering, fixed-layout EPUB and accessible PDF reflow."""

from collections import OrderedDict
from zipfile import ZipFile
import html
import json

from PySide6.QtCore import Qt, QBuffer, QIODevice, QRectF, QSize
from PySide6.QtGui import QImage, QPainter, QPixmap
from .epub import EpubBook
from ..reading.appearance import reading_colors, merge_text_rectangles



class PdfBook:
    """Adapta páginas PDF ao leitor; o documento de origem é somente leitura."""

    def __init__(self, path, ocr_records=None):
        from PySide6.QtPdf import QPdfDocument
        self.document = QPdfDocument(None)
        error = self.document.load(str(path))
        if error != QPdfDocument.Error.None_:
            self.document.close()
            if error in (QPdfDocument.Error.IncorrectPassword, QPdfDocument.Error.UnsupportedSecurityScheme):
                raise ValueError('Este PDF exige senha ou usa uma proteção ainda não suportada pelo CMX.')
            raise ValueError(f'Não foi possível abrir o PDF. Confira se o arquivo está completo.\nErro: {error.name}')
        count = self.document.pageCount()
        if count < 1:
            self.document.close()
            raise ValueError('O PDF não contém páginas disponíveis para leitura.')
        self.pages = range(count)
        self.native_document=self.document
        self.ocr_records=ocr_records or {}
        self.ocr_pages = {}
        if self.ocr_records:
            from .ocr import OcrPageText, OcrPdfDocument
            self.ocr_pages = {p: OcrPageText(record) for p, record in self.ocr_records.items()
                              if 0 <= p < count}
            if self.ocr_pages:
                self.document = OcrPdfDocument(self.native_document, self.ocr_pages)

    def page_size(self, index):
        size = self.document.pagePointSize(index)
        if size.width() <= 0 or size.height() <= 0:
            raise ValueError(f'A página {index + 1} tem dimensões inválidas.')
        factor = min(2.5, 6000 / max(size.width(), size.height()),
                     (16_000_000 / (size.width() * size.height())) ** 0.5)
        return max(1, round(size.width() * factor)), max(1, round(size.height() * factor))

    def pixmap(self, index):
        width, height = self.page_size(index)
        image = self.document.render(index, QSize(width, height))
        if image.isNull():
            raise ValueError(f'Não foi possível renderizar a página {index + 1} do PDF.')
        # PDFium pode renderizar o fundo transparente: mantém o papel branco.
        page = QPixmap(image.size())
        page.fill(Qt.GlobalColor.white)
        painter = QPainter(page)
        painter.drawImage(0, 0, image)
        painter.end()
        return page

    def text(self, index):
        return self.document.getAllText(index).text()

    def close(self):
        if self.document is not None:
            self.document.close()
            # PDFium can retain the local file handle until Qt destroys the document.
            self.native_document.deleteLater()
            self.document = self.native_document = None


class FixedEpubBook(PdfBook):
    """EPUB sem DRM em paginação estável; a versão de leitura existe só na memória.

    O mesmo documento Qt fornece busca e coordenadas de seleção. O EPUB original
    nunca é regravado. Redimensionar a janela não altera as páginas/anotações.
    """
    def __init__(self, path):
        try:
            import pymupdf
        except ImportError as error:
            raise ValueError('Para abrir EPUB, instale a dependência no terminal do CMX:\n\n'
                '.\\.venv\\Scripts\\python.exe -m pip install ' + 'PyMuPDF==2.0') from error
        from PySide6.QtPdf import QPdfDocument
        self.buffer = None
        self.document = QPdfDocument(None)
        try:
            with ZipFile(path) as archive:
                if archive.read('mimetype').strip() != b'application/epub+zip':
                    raise ValueError('Este arquivo não é um EPUB válido.')
                if sum(entry.file_size for entry in archive.infolist()) > 512 * 1024 * 1024:
                    raise ValueError('Este EPUB excede o limite de 512 MB de conteúdo descompactado.')
            with pymupdf.open(str(path)) as source:
                if source.needs_pass:
                    raise ValueError('Esta versão abre apenas EPUB sem DRM ou senha.')
                source.layout(width=595, height=842, fontsize=12)
                if not 0 < source.page_count <= 10000:
                    raise ValueError('O EPUB está vazio ou excede 10.000 páginas de leitura.')
                data = source.convert_to_pdf()
            self.buffer = QBuffer()
            self.buffer.setData(data)
            self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
            self.document.load(self.buffer)
            if self.document.status() != QPdfDocument.Status.Ready or self.document.pageCount() < 1:
                raise ValueError('Não foi possível preparar as páginas deste EPUB.')
            self.pages = range(self.document.pageCount())
        except Exception as error:
            self.close()
            if isinstance(error, ValueError):
                raise
            raise ValueError('Não foi possível abrir o EPUB. Confira se está completo e sem DRM.\n' + str(error)) from error

    def close(self):
        self.document.close()
        if self.buffer is not None:
            self.buffer.close()


class PdfReflowResources:
    """Local PDF resources; no generated document is written over the source."""
    def __init__(self, path):
        try:
            import pymupdf
        except ImportError as error:
            raise ValueError('Para usar PDF adaptável, instale PyMuPDF no ambiente do CMX:\n\n'
                '.\\.venv\\Scripts\\python.exe -m pip install PyMuPDF') from error
        self.engine = pymupdf
        self.source = pymupdf.open(str(path))
        self.images = {}
        self.warnings = set()
        if self.source.needs_pass:
            self.close()
            raise ValueError('Este PDF exige senha. Abra uma cópia desbloqueada para usar o modo adaptável.')

    def image(self, name):
        if name.startswith('original-'):
            page = self.source[int(name.split('-')[-1])]
            factor = min(2.0,1600/max(page.rect.width,page.rect.height))
            pix = page.get_pixmap(matrix=self.engine.Matrix(factor,factor),alpha=False)
            return QImage.fromData(pix.tobytes('png'))
        return QImage.fromData(self.images.get(name,b''))

    def close(self):
        self.images.clear()
        self.source.close()


class PdfReflowBook(EpubBook):
    """Reflows extracted PDF text while retaining original-page glyph coordinates.

    Each original page is one chapter. Stored annotations always use original
    PDF coordinates, so switching modes never rewrites their source geometry.
    """
    def __init__(self, path, progress=None, ocr_records=None):
        from ..reading.ocr_reflow import ocr_paragraphs
        from ..reading.mixed_pdf import (native_text_rectangles, unrepresented_ocr,
            table_boxes, full_page_raster, illustrated_scan, complex_vector_art,
            merge_segments, column_layout_stream)
        self.ocr_records=ocr_records or {}
        self.typography = None
        self.theme, self.margin, self.alignment = 'auto','medium','original'
        self.colors = reading_colors(self.theme)
        self.package = PdfReflowResources(path)
        self.document = self
        self.chapters, self.offsets, self.cache = [],[],OrderedDict()
        self.total, self.search_cache = 0,None
        self.source_count = len(self.package.source)
        self.scanned_pages = []
        self.ocr_reflow_pages = []
        self.mixed_pages = []
        self.visual_fallback_pages = []
        self.table_pages = []
        self.vector_fallback_pages = []
        try:
            if not 0 < self.source_count <= 3000:
                raise ValueError('O PDF está vazio ou excede 3.000 páginas originais no modo adaptável.')
            characters, image_bytes = 0,0
            for number,page in enumerate(self.package.source):
                if progress:
                    progress(number,self.source_count)
                record = self.ocr_records.get(number)
                raw_blocks = page.get_text('rawdict', sort=True)['blocks']
                text_rects = native_text_rectangles(raw_blocks, page.rotation_matrix)
                # A cached OCR result may cover a *whole* page which already
                # contains digital text. Keep the native text and remove only
                # OCR words whose rectangles coincide with a native text span.
                remaining = unrepresented_ocr(record, text_rects) if record else None
                ocr_content = ocr_paragraphs(remaining, page.rect.width, page.rect.height) if remaining else []
                tables = table_boxes(page)
                whole_raster = full_page_raster(raw_blocks, page.rect.width, page.rect.height)
                # Never discard an illustrated full-page scan just because its
                # words were OCR'ed. Users can read that page in facsimile.
                artwork_fallback = bool(whole_raster and illustrated_scan(whole_raster.get('image', b'')))
                vector_fallback = complex_vector_art(page,tables)
                facsimile = artwork_fallback or vector_fallback
                if vector_fallback:
                    self.vector_fallback_pages.append(number)
                content, text_blocks = [], []
                from_ocr = False
                if not facsimile:
                    segments = merge_segments(raw_blocks, ocr_content, tables,
                        skip_full_page=bool(ocr_content),width=page.rect.width,height=page.rect.height)
                    if sum(s.kind=='table' for s in segments) > 0:
                        self.table_pages.append(number)
                    if any(s.kind=='ocr' for s in segments) and any(s.kind=='native' for s in segments):
                        self.mixed_pages.append(number)
                    for segment in column_layout_stream(segments, page.rect.width):
                        if isinstance(segment, str):
                            # XHTML table wrappers preserve readable columns
                            # without altering text selection or PDF source boxes.
                            content.append(segment)
                            continue
                        if segment.kind == 'ocr':
                            paragraph = segment.value
                            from_ocr = True
                            text_blocks.append((paragraph.text, paragraph.characters))
                            content.append('<p>' + html.escape(paragraph.text) + '</p>')
                            characters += len(paragraph.text)
                        elif segment.kind in ('image', 'table'):
                            if segment.kind == 'table':
                                # Keep the ruled table as a visual crop instead
                                # of flattening unrelated rows into a paragraph.
                                bounds = self.package.engine.Rect(segment.bbox)
                                factor = min(2.0, 1300/max(1,bounds.width,bounds.height))
                                pix = page.get_pixmap(matrix=self.package.engine.Matrix(factor,factor),
                                    clip=bounds,alpha=False)
                                data = pix.tobytes('png')
                            else:
                                data = segment.value.get('image', b'')
                            image_bytes += len(data)
                            if image_bytes > 128*1024*1024:
                                raise ValueError('As imagens excedem o limite do modo adaptável. Use o PDF original.')
                            name = f'image-{number}-{len(self.package.images)}'
                            self.package.images[name] = data
                            box = self.package.engine.Rect(segment.bbox)
                            w = min(515.0,max(1,box.width));h = w*box.height/max(1,box.width)
                            if h>700:w*=700/h;h=700
                            if segment.kind == 'table':
                                content.append('<p>Tabela preservada como imagem (consulte o PDF original para copiar suas células).</p>')
                            content.append(f'<p><img src="cmxepub:/{name}" width="{w}" height="{h}" /></p>')
                        else:
                            block = segment.value
                            chars = []
                            for line in block.get('lines',[]):
                                if chars and chars[-1][0] != ' ':
                                    chars.append((' ',None))
                                for span in line.get('spans',[]):
                                    for item in span.get('chars',[]):
                                        char = item['c']
                                        if char.isspace():
                                            char = ' '
                                            if not chars or chars[-1][0]==' ':continue
                                        box = self.package.engine.Rect(item['bbox'])*page.rotation_matrix
                                        for c in char:
                                            chars.append((c,(box.x0,box.y0,box.width,box.height)))
                            while chars and chars[-1][0]==' ':chars.pop()
                            text = ''.join(c for c,_ in chars)
                            if not text.strip():continue
                            characters += len(chars)
                            text_blocks.append((text,chars))
                            content.append('<p>'+html.escape(text)+'</p>')
                        if characters > 2_000_000:
                            raise ValueError('O texto excede o limite do modo adaptável.')
                    if from_ocr:
                        self.ocr_reflow_pages.append(number)
                else:
                    self.visual_fallback_pages.append(number)
                    # OCR stays persisted and searchable in original mode; the
                    # adapted view must not silently drop photographs/artwork.
                fallback = facsimile or (not text_blocks and not content)
                if fallback:
                    self.scanned_pages.append(number)
                    # Keep the complete page, including vector art, when text is unavailable.
                    w,h = page.rect.width,page.rect.height
                    factor=min(515/max(1,w),740/max(1,h))
                    content=[f'<p><img src="cmxepub:/original-{number}" width="{w*factor}" height="{h*factor}" /></p>']
                self.chapters.append({'href':f'pdf/page/{number}','html':''.join(content),'css':'',
                    'title':f'Página original {number+1}','source_blocks':text_blocks,
                    'fallback':fallback,'from_ocr':from_ocr,'facsimile':facsimile,
                    'mixed':number in self.mixed_pages,'tables':number in self.table_pages})
                self.offsets.append(self.total)
                count=max(1,self.chapter(number).pageCount())
                self.chapters[-1]['count']=count
                self.total+=count
                if self.total>10000:raise ValueError('O PDF excede 10.000 páginas adaptadas.')
            self.pages=range(self.total)
            self.by_href={c['href']:i for i,c in enumerate(self.chapters)}
            self.package.warnings.add('PDF adaptável: confira tabelas, fórmulas e diagramações complexas em PDF original.')
            if self.ocr_reflow_pages:
                self.package.warnings.add(f'{len(self.ocr_reflow_pages)} página(s) reorganizada(s) com texto OCR local. Confira o reconhecimento no PDF original.')
            if self.scanned_pages:
                self.package.warnings.add(f'{len(self.scanned_pages)} página(s) mantida(s) como imagem por ausência de texto adaptável. Confira o PDF original.')
            if self.mixed_pages:
                self.package.warnings.add(f'{len(self.mixed_pages)} página(s) com OCR e texto digital combinados, sem duplicar palavras sobrepostas.')
            if self.table_pages:
                self.package.warnings.add(f'{len(self.table_pages)} página(s) com tabelas preservadas visualmente; a cópia das células exige consultar o original.')
            if self.visual_fallback_pages:
                self.package.warnings.add(f'{len(self.visual_fallback_pages)} página(s) de composição complexa preservada(s) como imagem para evitar perda de figuras. Use o PDF original para pesquisar/copiar o OCR.')
            if self.vector_fallback_pages:
                self.package.warnings.add(f'{len(self.vector_fallback_pages)} página(s) com gráfico ou desenho vetorial preservada(s) como imagem.')
        except Exception:
            self.close()
            raise

    def chapter(self,index):
        doc=super().chapter(index)
        entry=self.chapters[index]
        if 'source_chars' not in entry:
            if entry.get('from_ocr'):
                # Stable UTF-16 mapping of Tesseract glyphs to original PDF
                # word rectangles. Do not rely on QTextDocument.find here.
                from ..reading.ocr_reflow import source_character_positions
                entry['source_chars'] = source_character_positions(
                    doc.toPlainText(), entry['source_blocks'])
            else:
                # Preserve the native-text mapping validated in past releases.
                source_chars=[]
                position=0
                for text,chars in entry['source_blocks']:
                    cursor=doc.find(text,position)
                    if cursor.isNull():
                        raise ValueError(f'Não foi possível mapear o texto da página {index+1}. Use o PDF original.')
                    start=cursor.selectionStart()
                    position=cursor.selectionEnd()
                    for char,box in chars:
                        end=start+(2 if ord(char)>0xffff else 1)
                        if box is not None:source_chars.append((start,end,box))
                        start=end
                entry['source_chars']=source_chars
            del entry['source_blocks']
        return doc

    def source_rectangles(self,anchor):
        resolved=self.resolve_anchor(anchor)
        if not resolved:return []
        chapter,start,end=resolved
        boxes=[QRectF(*box) for a,b,box in self.chapters[chapter]['source_chars'] if a<end and b>start]
        return [[r.x(),r.y(),r.width(),r.height()] for r in merge_text_rectangles(boxes)]

    def old_range_anchor(self,page,text,rectangles):
        if not 0<=page<self.source_count:return None
        if not text:return None  # Page markers retain their original page number.
        boxes=[QRectF(*r) for r in rectangles]
        candidates=[]
        for start,end,_ in self.matches(page,text):
            anchor=self.range_anchor(page,start,end)
            source=self.source_rectangles(anchor)
            score=sum(r.intersected(QRectF(*b)).width()*r.intersected(QRectF(*b)).height()
                      for r in boxes for b in source if r.intersects(QRectF(*b)))
            if score>0:candidates.append((score,start,end))
        candidates.sort(reverse=True)
        if candidates and (len(candidates)==1 or candidates[0][0]>candidates[1][0]*1.1):
            return self.range_anchor(page,candidates[0][1],candidates[0][2])
        return None

    def project_record(self,row,text_key):
        row=dict(row)
        if not row[text_key] and 0<=row['page']<self.source_count:
            row['page']=self.offsets[row['page']]
            row['rectangles']='[]'
            return row
        anchor=json.loads(row['anchor']) if row['anchor'] else None
        boxes=self.anchor_boxes(anchor) if anchor else {}
        row['page']=min(boxes) if boxes else -1
        row['rectangles']=json.dumps(boxes.get(row['page'],[]))
        row['page_boxes']=boxes
        return row
