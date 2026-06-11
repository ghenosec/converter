from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()


SUPPORTED_INPUT_EXTENSIONS = {
    ".heic",
    ".heif",
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".tiff",
    ".tif",
    ".bmp",
}

OUTPUT_FORMATS = {
    "PNG": (".png", "PNG"),
    "JPG": (".jpg", "JPEG"),
    "WEBP": (".webp", "WEBP"),
    "TIFF": (".tiff", "TIFF"),
    "BMP": (".bmp", "BMP"),
}


@dataclass(frozen=True)
class ConversionResult:
    source_path: Path
    output_path: Path | None
    success: bool
    message: str


def get_unique_output_path(base_path: Path, extension: str) -> Path:
    """Return base_path + extension, adding _1, _2, ... when needed."""
    candidate = base_path.with_suffix(extension)
    index = 1

    while candidate.exists():
        candidate = base_path.with_name(f"{base_path.name}_{index}").with_suffix(extension)
        index += 1

    return candidate


def discover_images(folder: Path, recursive: bool = False) -> list[Path]:
    pattern = "**/*" if recursive else "*"
    return sorted(
        path
        for path in folder.glob(pattern)
        if path.is_file() and path.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS
    )


class ImageConverter:
    def convert_batch(
        self,
        source_paths: Iterable[Path | str],
        output_format: str,
        output_dir: Path | str | None,
        quality: int = 90,
    ) -> list[ConversionResult]:
        return [
            self.convert_image(source_path, output_format, output_dir, quality)
            for source_path in source_paths
        ]

    def convert_image(
        self,
        source_path: Path | str,
        output_format: str,
        output_dir: Path | str | None,
        quality: int = 90,
    ) -> ConversionResult:
        source = Path(source_path)
        normalized_format = output_format.upper()

        try:
            if source.suffix.lower() not in SUPPORTED_INPUT_EXTENSIONS:
                raise ValueError(f"Formato de entrada nao suportado: {source.suffix}")

            if normalized_format not in OUTPUT_FORMATS:
                raise ValueError(f"Formato de saida nao suportado: {output_format}")

            destination_dir = Path(output_dir) if output_dir else source.parent
            destination_dir.mkdir(parents=True, exist_ok=True)

            extension, pillow_format = OUTPUT_FORMATS[normalized_format]
            output_path = get_unique_output_path(destination_dir / source.stem, extension)

            with Image.open(source) as image:
                image = ImageOps.exif_transpose(image)
                image = self._prepare_image_for_format(image, normalized_format)
                save_options = self._save_options(normalized_format, quality)
                image.save(output_path, pillow_format, **save_options)

            return ConversionResult(
                source_path=source,
                output_path=output_path,
                success=True,
                message=f"Convertido com sucesso: {output_path.name}",
            )
        except Exception as exc:
            return ConversionResult(
                source_path=source,
                output_path=None,
                success=False,
                message=f"Erro ao converter {source.name}: {exc}",
            )

    @staticmethod
    def _prepare_image_for_format(image: Image.Image, output_format: str) -> Image.Image:
        if output_format in {"JPG", "BMP"}:
            return _flatten_to_rgb(image)

        if output_format == "PNG" and image.mode == "P":
            return image.convert("RGBA")

        return image.copy()

    @staticmethod
    def _save_options(output_format: str, quality: int) -> dict[str, int | bool]:
        bounded_quality = max(1, min(100, int(quality)))

        if output_format == "JPG":
            return {"quality": bounded_quality, "optimize": True, "progressive": True}

        if output_format == "PNG":
            return {"optimize": True, "compress_level": 9}

        if output_format == "WEBP":
            return {"quality": bounded_quality, "method": 6}

        return {}


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"} or (
        image.mode == "P" and "transparency" in image.info
    ):
        rgba_image = image.convert("RGBA")
        background = Image.new("RGBA", rgba_image.size, (255, 255, 255, 255))
        background.alpha_composite(rgba_image)
        return background.convert("RGB")

    if image.mode != "RGB":
        return image.convert("RGB")

    return image.copy()
