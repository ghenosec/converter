import tempfile
import unittest
from pathlib import Path

from PIL import Image

from converter import ConversionResult, ImageConverter, get_unique_output_path


class ConverterTests(unittest.TestCase):
    def test_unique_output_path_adds_incrementing_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            original = folder / "photo.png"
            first_collision = folder / "photo_1.png"
            original.write_text("existing", encoding="utf-8")
            first_collision.write_text("existing", encoding="utf-8")

            result = get_unique_output_path(folder / "photo", ".png")

            self.assertEqual(result, folder / "photo_2.png")

    def test_convert_image_preserves_stem_and_writes_requested_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "sample.png"
            output_dir = folder / "out"
            output_dir.mkdir()
            Image.new("RGBA", (8, 8), (20, 120, 220, 180)).save(source)

            converter = ImageConverter()
            result = converter.convert_image(source, "JPG", output_dir, quality=88)

            self.assertTrue(result.success)
            self.assertEqual(result.output_path, output_dir / "sample.jpg")
            with Image.open(result.output_path) as converted:
                self.assertEqual(converted.format, "JPEG")
                self.assertEqual(converted.mode, "RGB")

    def test_convert_batch_continues_after_individual_file_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            valid = folder / "valid.png"
            broken = folder / "broken.png"
            Image.new("RGB", (4, 4), "red").save(valid)
            broken.write_text("not an image", encoding="utf-8")

            converter = ImageConverter()
            results = converter.convert_batch([broken, valid], "PNG", None, quality=90)

            self.assertEqual(len(results), 2)
            self.assertFalse(results[0].success)
            self.assertIsInstance(results[0], ConversionResult)
            self.assertTrue(results[1].success)
            self.assertEqual(results[1].output_path, folder / "valid_1.png")


if __name__ == "__main__":
    unittest.main()
