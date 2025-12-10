import asyncio
from pathlib import Path
from PIL import Image
from worker.app.logging import get_logger

logger = get_logger(__name__)


class ImageConverter:
    def __init__(self, storage_path: str):
        self.storage_path = Path(storage_path)
        self.pdfs_path = self.storage_path / "pdfs"
        self.pdfs_path.mkdir(parents=True, exist_ok=True)

    async def convert_to_pdf(
        self, input_path: str, file_id: str, file_format: str
    ) -> str:
        input_file = Path(input_path)
        output_file = self.pdfs_path / f"{file_id}.pdf"

        try:
            loop = asyncio.get_event_loop()
            if file_format.lower() == "eps":
                await loop.run_in_executor(
                    None, self._convert_eps_to_pdf, input_file, output_file
                )
            else:
                await loop.run_in_executor(
                    None, self._convert_image_to_pdf, input_file, output_file
                )

            logger.info(
                "conversion_successful",
                file_id=file_id,
                input_format=file_format,
                output_path=str(output_file),
            )
            return str(output_file)

        except Exception as e:
            logger.error(
                "conversion_failed",
                file_id=file_id,
                error=str(e),
                input_path=input_path,
            )
            raise

    def _convert_image_to_pdf(self, input_path: Path, output_path: Path):
        with Image.open(input_path) as img:
            if img.mode == "RGBA":
                rgb_img = Image.new("RGB", img.size, (255, 255, 255))
                rgb_img.paste(img, mask=img.split()[3])
                img = rgb_img
            elif img.mode != "RGB":
                img = img.convert("RGB")

            img.save(output_path, "PDF", resolution=100.0)

    def _convert_eps_to_pdf(self, input_path: Path, output_path: Path):
        with Image.open(input_path) as img:
            if img.mode != "RGB":
                img = img.convert("RGB")
            img.save(output_path, "PDF")

