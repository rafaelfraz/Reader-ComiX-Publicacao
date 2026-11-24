# Extensões da comunidade — direção futura (não implementada)

A detecção e tradução de balões foi removida do núcleo oficial do Reader.ComiX 2 para manter o aplicativo leve, rápido e acessível sem GPU.

Pessoas interessadas poderão desenvolver **projetos independentes de código aberto**, por exemplo um tradutor de quadrinhos que receba uma página ou um recorte, detecte balões, reconheça texto, traduza e produza uma imagem ou arquivo de sobreposição à parte.

## Proposta de integração futura

Se houver demanda, poderemos documentar um protocolo de extensão opcional com: identificação da página, extração sob permissão do usuário, entrada em formatos de imagem, saída estruturada com caixas normalizadas e textos traduzidos, permissões explícitas de acesso a arquivos, e execução em processo separado.

Esse protocolo **ainda não existe**. Não estamos alegando que o Reader já suporta instalar plug-ins. Regras de versão, validação de entradas, isolamento de processos, direitos autorais e licenças dos modelos deverão ser definidos antes de aceitar extensões.

O núcleo oficial não exigirá Tesseract para balões, OpenCV, ONNX nem modelos de tradução de imagens. Seu funcionamento não deverá ser degradado pela ausência de qualquer extensão.
