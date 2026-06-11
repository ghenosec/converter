# Conversor de Imagens

Aplicativo desktop local em Python/Tkinter para conversao em lote de imagens, com foco em arquivos `.HEIC` e `.HEIF`.

## Formatos

Entrada suportada:

- `.heic`
- `.heif`
- `.jpg`
- `.jpeg`
- `.png`
- `.webp`
- `.tiff`
- `.tif`
- `.bmp`

Saida suportada:

- PNG
- JPG
- WebP
- TIFF
- BMP

## Instalar

Requer Python 3.10 ou superior.

```bash
pip install -r requirements.txt
```

## Rodar

```bash
python main.py
```

## Uso

1. Clique em **Selecionar arquivos** para escolher uma ou varias imagens.
2. Clique em **Selecionar pasta** para carregar imagens suportadas de uma pasta.
3. Escolha o formato de saida.
4. Para JPG, ajuste a qualidade no slider.
5. Opcionalmente, clique em **Escolher destino**. Se nenhum destino for escolhido, cada imagem convertida sera salva na mesma pasta do arquivo original.
6. Clique em **Converter**.
7. Acompanhe a barra de progresso, o contador e o log.
8. Ao final, use **Abrir destino** para abrir a pasta de saida.

Arquivos existentes nao sao sobrescritos. Se `foto.jpg` ja existir, o app salva como `foto_1.jpg`, `foto_2.jpg` e assim por diante.

## Drag & drop

O app tem suporte opcional a drag & drop quando `tkinterdnd2` estiver instalado no ambiente:

```bash
pip install tkinterdnd2
```

Essa dependencia e opcional e nao e necessaria para usar os botoes da interface.

## Notas por sistema

### macOS

Pode ser necessario instalar `libheif` para suporte HEIC completo:

```bash
brew install libheif
```

### Windows

No Windows, o `pillow-heif` ja inclui as dependencias necessarias para suporte HEIC.

## Estrutura

```text
converter/
├── main.py
├── converter.py
├── requirements.txt
├── README.md
├── assets/
│   ├── app_icon.png
│   └── app_icon.ico
└── tests/
    └── test_converter.py
```
