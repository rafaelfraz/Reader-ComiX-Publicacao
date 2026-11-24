"""Synthetic mixed PDF, safe to redistribute; no private content used."""
import json
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import pymupdf

ROOT=Path(__file__).resolve().parents[1]
SAMPLES=ROOT/'samples'
SAMPLES.mkdir(exist_ok=True)
OUTPUT=SAMPLES/'PDF_misto_PR2_passo3B.pdf'
RECORDS=SAMPLES/'OCR_misto_referencia_PR2_3B.json'
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FONT_BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'

def font(size,bold=False):
    try:return ImageFont.truetype(FONT_BOLD if bold else FONT,size)
    except OSError:return ImageFont.load_default()

def png(image):
    stream=BytesIO();image.save(stream,format='PNG');return stream.getvalue()

def ocr(words):
    return {'version':1,'confidence':94,'language':'por','psm':6,'dpi':200,'rotation':0,'contrast':False,
            'words':[{'text':w,'bbox':[x,y,ww,hh],'line':[block,para,line],'confidence':95}
                     for w,x,y,ww,hh,block,para,line in words]}

pdf=pymupdf.open()
page=pdf.new_page(width=595,height=842)
page.insert_text((45,65),'PAGINA 1 - TEXTO DIGITAL',fontsize=19)
page.insert_text((45,120),'Este paragrafo nasceu digital e deve ser adaptavel.',fontsize=12)
page.insert_text((45,145),'A fotografia abaixo deve permanecer colorida.',fontsize=12)
photograph=Image.new('RGB',(380,180))
for y in range(180):
 for x in range(380):
  photograph.putpixel((x,y),(int(40+170*x/380),int(110+90*y/180),int(180-110*x/380)))
page.insert_image(pymupdf.Rect(45,195,425,375),stream=png(photograph))
page.insert_text((45,430),'Depois da fotografia o texto continua.',fontsize=12)

page=pdf.new_page(width=595,height=842)
image=Image.new('RGB',(1190,1684),'white');paint=ImageDraw.Draw(image)
paint.text((110,130),'PAGINA 2 - APENAS DIGITALIZADA',font=font(44,True),fill='#191919')
paint.text((110,320),'O OCR permite reorganizar esta pagina.',font=font(36),fill='#171717')
paint.text((110,430),'O original deve permanecer sem alteracoes.',font=font(34),fill='#171717')
page.insert_image(page.rect,stream=png(image))
records={
 '1':ocr([('PAGINA',55,65,100,22,1,1,1),('2',170,65,15,22,1,1,1),('DIGITALIZADA',210,65,240,22,1,1,1),
           ('O',55,160,18,18,2,1,1),('OCR',80,160,60,18,2,1,1),('permite',145,160,102,18,2,1,1),('reorganizar',252,160,155,18,2,1,1),('esta',413,160,55,18,2,1,1),('pagina',55,180,93,18,2,1,2),
           ('O',55,215,18,18,3,1,1),('original',78,215,102,18,3,1,1),('deve',185,215,70,18,3,1,1),('permanecer',260,215,157,18,3,1,1),('integro',425,215,90,18,3,1,1)])}

page=pdf.new_page(width=595,height=842)
page.insert_text((40,54),'PAGINA 3 - CONTEUDO HIBRIDO',fontsize=19)
page.insert_text((40,100),'Texto digital antes da area escaneada.',fontsize=12)
scan=Image.new('RGB',(750,170),'white');p=ImageDraw.Draw(scan)
p.text((25,30),'Texto reconhecido pelo OCR nesta imagem.',fill='#111111',font=font(26))
page.insert_image(pymupdf.Rect(40,160,540,274),stream=png(scan))
page.insert_text((40,315),'Texto digital depois do recorte escaneado.',fontsize=12)
page.insert_image(pymupdf.Rect(40,354,360,507),stream=png(photograph))
page.insert_text((40,545),'Imagem preservada e texto pesquisavel.',fontsize=12)
# One OCR word duplicates the native header, the others belong to the raster.
records['2']=ocr([
 ('Texto',40,88,36,13,1,1,1),
 ('Texto',57,180,40,24,2,1,1),('reconhecido',105,180,155,24,2,1,1),
 ('pelo',265,180,55,24,2,1,1),('OCR',325,180,50,24,2,1,1),
 ('nesta',380,180,70,24,2,1,1),('imagem',455,180,84,24,2,1,1)])

page=pdf.new_page(width=595,height=842)
page.insert_text((45,54),'PAGINA 4 - TABELA E TEXTO',fontsize=19)
page.insert_text((45,98),'O titulo e esta frase devem continuar adaptaveis.',fontsize=12)
xs=[45,210,370,535]; ys=[155,200,245,290]
for x in xs:page.draw_line((x,ys[0]),(x,ys[-1]),color=(0,0,0),width=1)
for y in ys:page.draw_line((xs[0],y),(xs[-1],y),color=(0,0,0),width=1)
for row,cells in enumerate([('PRODUTO','QTD','PRECO'),('Papel','02','12,00'),('Caneta','05','3,00')]):
 for col,value in enumerate(cells):page.insert_text((xs[col]+8,ys[row]+28),value,fontsize=11)
page.insert_text((45,370),'Texto normal continua depois da tabela.',fontsize=12)

page=pdf.new_page(width=595,height=842)
illustrated=Image.new('RGB',(1190,1684),'#fbfbfb');p=ImageDraw.Draw(illustrated)
p.text((100,120),'PAGINA 5 - SCAN COM ILUSTRACAO',font=font(40,True),fill='#141414')
for y in range(450,1100):
 for x in range(120,1060):
  illustrated.putpixel((x,y),(int(90+120*(x-120)/940),int(60+100*(y-450)/650),int(140-70*(x-120)/940)))
p.text((145,1180),'A FOTO COLORIDA NAO DEVE SUMIR.',font=font(39),fill='#151515')
page.insert_image(page.rect,stream=png(illustrated))
records['4']=ocr([('PAGINA',50,60,110,24,1,1,1),('SCAN',200,60,70,24,1,1,1),('ILUSTRACAO',285,60,195,24,1,1,1),
                  ('A',73,590,20,24,2,1,1),('FOTO',100,590,85,24,2,1,1),('COLORIDA',192,590,145,24,2,1,1)])

page=pdf.new_page(width=595,height=842)
page.insert_text((45,54),'PAGINA 6 - DUAS COLUNAS',fontsize=18)
page.insert_text((45,110),'COLUNA ESQUERDA',fontsize=12)
page.insert_text((45,142),'Primeiro vem este paragrafo.',fontsize=12)
page.insert_text((45,173),'A leitura segue aqui.',fontsize=12)
page.insert_text((325,110),'COLUNA DIREITA',fontsize=12)
page.insert_text((325,142),'Depois vem este paragrafo.',fontsize=12)
page.insert_text((325,173),'A coluna termina aqui.',fontsize=12)


page=pdf.new_page(width=595,height=842)
page.insert_text((45,54),'PAGINA 7 - GRAFICO VETORIAL',fontsize=18)
page.insert_text((45,115),'O diagrama vetorial abaixo precisa permanecer visivel.',fontsize=12)
# True vector drawing: lines and nodes, not JPEG/PNG image blocks.
for i in range(8):
    x=65+i*50
    top=230+(i%3)*22
    page.draw_rect(pymupdf.Rect(x,top,x+35,430),color=(0,0.1,0.35),fill=(0.12+i*.06,0.35,0.78-i*.05),width=1)
for i in range(6):
    page.draw_line((60,470+i*14),(510,470+i*14),color=(0.4,0.4,0.4),width=.7)
page.insert_text((45,620),'Os dados numericos permanecem no PDF original.',fontsize=12)

pdf.save(OUTPUT,garbage=4,deflate=True);pdf.close()
RECORDS.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
print('Created',OUTPUT,OUTPUT.stat().st_size,'bytes', 'records',len(records))
