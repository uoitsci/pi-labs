"""HDMI capture for visual testing via USB capture device."""
import subprocess
import time
from pathlib import Path
from typing import Optional

try:
    from PIL import Image
    import numpy as np

    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class HDMICapture:
    """Capture screenshots from HDMI capture device.

    Uses ffmpeg to grab frames from a V4L2 capture device
    (USB HDMI capture card).
    """

    def __init__(self, device: str = "/dev/video0", resolution: str = "1920x1080"):
        """Initialize HDMI capture.

        Args:
            device: V4L2 device path
            resolution: Capture resolution (WxH)
        """
        self.device = device
        self.resolution = resolution

    def capture_frame(self, output_path: str) -> Path:
        """Capture a single frame to file.

        Args:
            output_path: Path to save the captured image (PNG recommended)

        Returns:
            Path to the captured image

        Raises:
            RuntimeError: If capture fails
        """
        output = Path(output_path)

        # Use ffmpeg to capture a single frame
        cmd = [
            "ffmpeg",
            "-f",
            "v4l2",
            "-video_size",
            self.resolution,
            "-i",
            self.device,
            "-frames:v",
            "1",
            "-y",  # Overwrite
            str(output),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg capture failed: {result.stderr}")

        if not output.exists():
            raise RuntimeError(f"Capture file not created: {output}")

        return output

    def capture_image(self) -> "Image.Image":
        """Capture a frame and return as PIL Image.

        Returns:
            PIL Image object

        Raises:
            ImportError: If PIL not available
            RuntimeError: If capture fails
        """
        if not PIL_AVAILABLE:
            raise ImportError("Pillow is required. Install with: uv add pillow")

        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name

        try:
            self.capture_frame(temp_path)
            return Image.open(temp_path)
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def wait_for_stable_image(
        self, timeout: float = 30, stability_threshold: float = 0.01, check_interval: float = 1.0
    ) -> bool:
        """Wait for the displayed image to stabilize (stop changing).

        Useful for waiting for desktop to fully load.

        Args:
            timeout: Maximum seconds to wait
            stability_threshold: Maximum allowed change ratio (0-1)
            check_interval: Seconds between checks

        Returns:
            True if image stabilized, False if timeout
        """
        if not PIL_AVAILABLE:
            raise ImportError("Pillow is required. Install with: uv add pillow")

        start = time.time()
        prev_image: Optional[Image.Image] = None

        while time.time() - start < timeout:
            try:
                current = self.capture_image()

                if prev_image is not None:
                    # Compare images
                    diff = self._image_difference(prev_image, current)
                    if diff < stability_threshold:
                        return True

                prev_image = current
            except RuntimeError:
                pass  # Capture failed, retry

            time.sleep(check_interval)

        return False

    def _image_difference(self, img1: "Image.Image", img2: "Image.Image") -> float:
        """Calculate difference ratio between two images.

        Args:
            img1: First image
            img2: Second image

        Returns:
            Difference ratio (0 = identical, 1 = completely different)
        """
        if img1.size != img2.size:
            return 1.0

        arr1 = np.array(img1.convert("RGB"))
        arr2 = np.array(img2.convert("RGB"))

        diff = np.abs(arr1.astype(float) - arr2.astype(float))
        return diff.mean() / 255.0

    def get_mean_brightness(self, image_path: str) -> float:
        """Get mean brightness of an image.

        Args:
            image_path: Path to image file

        Returns:
            Mean brightness (0-255)
        """
        if not PIL_AVAILABLE:
            raise ImportError("Pillow is required. Install with: uv add pillow")

        img = Image.open(image_path).convert("L")  # Grayscale
        return np.array(img).mean()

    def is_blank_screen(self, image_path: str, threshold: float = 10.0) -> bool:
        """Check if screen is blank (very dark).

        Args:
            image_path: Path to image file
            threshold: Brightness threshold below which is considered blank

        Returns:
            True if screen appears blank
        """
        return self.get_mean_brightness(image_path) < threshold
