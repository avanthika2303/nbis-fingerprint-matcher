"""
Fingerprint Service module.
Handles interaction with NIST Biometric Image Software (NBIS) tools:
- MINDTCT: Minutiae detection from fingerprint images (.xyt generation)
- BOZORTH3: Minutiae-based fingerprint matching score computation
"""

import os
import re
import shutil
import logging
import tempfile
import subprocess
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
from werkzeug.datastructures import FileStorage
from PIL import Image, UnidentifiedImageError

logger = logging.getLogger(__name__)


class FingerprintServiceError(Exception):
    """Custom exception class for fingerprint service errors."""
    pass


class FingerprintService:
    """
    Orchestrates the 1-to-1 fingerprint comparison workflow using NBIS tools.
    Zero permanent storage; all operations are conducted inside temporary workspaces.
    """

    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "bmp", "wsq"}
    DEFAULT_THRESHOLD = 40
    EXECUTION_TIMEOUT = 60  # seconds

    def __init__(
        self,
        mindtct_path: Optional[str] = None,
        bozorth3_path: Optional[str] = None,
        threshold: Optional[int] = None
    ):
        """
        Initialize the service with configurable NBIS tool paths and match threshold.
        Falls back to environment variables or system defaults.
        """
        self.mindtct_cmd = mindtct_path or os.getenv("NBIS_MINDTCT", "mindtct").strip()
        self.bozorth3_cmd = bozorth3_path or os.getenv("NBIS_BOZORTH3", "bozorth3").strip()

        # Parse threshold
        env_threshold = os.getenv("MATCH_THRESHOLD", str(self.DEFAULT_THRESHOLD))
        try:
            self.threshold = int(threshold if threshold is not None else env_threshold)
        except ValueError:
            logger.warning(
                f"Invalid MATCH_THRESHOLD value '{env_threshold}'. Defaulting to {self.DEFAULT_THRESHOLD}."
            )
            self.threshold = self.DEFAULT_THRESHOLD

    _wsl_cache: Dict[str, Tuple[Optional[str], bool]] = {}

    def is_allowed_file(self, filename: str) -> bool:
        """Verify whether the file has an allowed fingerprint image extension."""
        if not filename or "." not in filename:
            return False
        ext = filename.rsplit(".", 1)[1].lower()
        return ext in self.ALLOWED_EXTENSIONS

    def _is_wsl_available(self, cmd_name: str) -> Tuple[bool, Optional[str]]:
        """
        Check if WSL has the executable available in its PATH or at the specified path.
        Returns:
            Tuple of (is_available, resolved_path)
        """
        if not shutil.which("wsl"):
            return False, None

        try:
            # If an absolute Linux path was provided
            if cmd_name.startswith("/"):
                check_cmd = ["wsl", "-e", "test", "-x", cmd_name]
                res = subprocess.run(check_cmd, capture_output=True, timeout=15)
                if res.returncode == 0:
                    return True, cmd_name

            # Check binary name in WSL PATH
            bin_name = Path(cmd_name).name.replace(".exe", "")
            res = subprocess.run(["wsl", "-e", "which", bin_name], capture_output=True, text=True, timeout=15)
            if res.returncode == 0 and res.stdout.strip():
                return True, res.stdout.strip()
        except Exception as e:
            logger.debug(f"WSL availability check for {cmd_name} failed: {e}")
            return False, None
        return False, None

    @staticmethod
    def _to_wsl_path(win_path: Path) -> str:
        """Translate a Windows filesystem path to its WSL mount path (/mnt/c/...)."""
        p = win_path.resolve()
        drive = p.drive.replace(":", "").lower()
        posix = p.as_posix().split(":", 1)[-1]
        return f"/mnt/{drive}{posix}"

    def _resolve_tool(self, cmd_str: str) -> Tuple[Optional[str], bool]:
        """
        Check if tool is available natively or via WSL.
        Returns:
            Tuple of (resolved_path_or_command, is_wsl_bool)
        """
        if not cmd_str:
            return None, False

        clean_cmd = cmd_str.strip()

        # Check cache first
        if clean_cmd in self._wsl_cache:
            return self._wsl_cache[clean_cmd]

        # Handle 'wsl <cmd>' prefix
        force_wsl = False
        if clean_cmd.lower().startswith("wsl "):
            force_wsl = True
            clean_cmd = clean_cmd[4:].strip()

        # If placeholder path was left in .env (e.g. C:\path\to\mindtct.exe)
        if "\\path\\to\\" in clean_cmd.lower() or "/path/to/" in clean_cmd.lower():
            clean_cmd = Path(clean_cmd).name.replace(".exe", "")

        # 1. Native Windows check (skip if force_wsl or posix path)
        if not force_wsl and not clean_cmd.startswith("/"):
            resolved = shutil.which(clean_cmd)
            if resolved:
                self._wsl_cache[cmd_str] = (resolved, False)
                return resolved, False
            if os.path.isfile(clean_cmd) and os.access(clean_cmd, os.X_OK):
                abs_path = os.path.abspath(clean_cmd)
                self._wsl_cache[cmd_str] = (abs_path, False)
                return abs_path, False

        # 2. Check WSL
        wsl_ok, resolved_wsl_path = self._is_wsl_available(clean_cmd)
        if wsl_ok:
            result = (resolved_wsl_path or clean_cmd, True)
            self._wsl_cache[cmd_str] = result
            return result

        result = (None, False)
        self._wsl_cache[cmd_str] = result
        return result

    def check_tools_availability(self) -> Dict[str, Any]:
        """
        Check whether MINDTCT and BOZORTH3 are found and accessible.
        Used for system health checks and startup validation.
        """
        mindtct_res, mindtct_is_wsl = self._resolve_tool(self.mindtct_cmd)
        bozorth3_res, bozorth3_is_wsl = self._resolve_tool(self.bozorth3_cmd)

        ready = bool(mindtct_res and bozorth3_res)
        return {
            "ready": ready,
            "threshold": self.threshold,
            "is_wsl": bool(mindtct_is_wsl or bozorth3_is_wsl),
            "mindtct": {
                "configured": self.mindtct_cmd,
                "resolved": f"wsl {mindtct_res}" if mindtct_is_wsl else mindtct_res,
                "available": bool(mindtct_res)
            },
            "bozorth3": {
                "configured": self.bozorth3_cmd,
                "resolved": f"wsl {bozorth3_res}" if bozorth3_is_wsl else bozorth3_res,
                "available": bool(bozorth3_res)
            }
        }

    def _resolve_executable(self, tool_name: str, cmd_str: str) -> Tuple[str, bool]:
        """
        Verify that the executable command exists on PATH, filesystem, or WSL.
        Raises FingerprintServiceError if missing.
        """
        resolved, is_wsl = self._resolve_tool(cmd_str)
        if not resolved:
            raise FingerprintServiceError(
                f"NBIS executable '{tool_name}' was not found at '{cmd_str}'. "
                f"Please install NBIS and verify that '{cmd_str}' is in your PATH, configured in .env, or installed in WSL."
            )
        return resolved, is_wsl

    def _prepare_image(self, file_storage: FileStorage, label: str, temp_dir: Path) -> Path:
        """
        Safely write and preprocess the uploaded fingerprint image in the temporary directory.
        - WSQ files are written directly.
        - Standard image formats (PNG, JPG, JPEG, BMP) are validated with Pillow,
          converted to standard 8-bit grayscale ('L') with 500 DPI, and saved as compliant JPEG.
        """
        original_name = file_storage.filename or f"{label}.png"
        ext = original_name.rsplit(".", 1)[1].lower() if "." in original_name else "png"

        if ext == "wsq":
            # Direct binary write for WSQ format
            target_path = temp_dir / f"{label}_input.wsq"
            file_storage.seek(0)
            target_path.write_bytes(file_storage.read())
            return target_path

        # Standard raster formats: validate and normalize
        try:
            file_storage.seek(0)
            with Image.open(file_storage) as img:
                img.load()  # Verify image can be parsed
                # Convert to 8-bit grayscale
                grayscale_img = img.convert("L")
                target_path = temp_dir / f"{label}_prepared.jpg"
                # Save as standard baseline JPEG with 500 DPI (standard for fingerprint minutiae extraction)
                grayscale_img.save(target_path, format="JPEG", quality=95, dpi=(500, 500))
                return target_path
        except UnidentifiedImageError:
            raise FingerprintServiceError(
                f"The uploaded {label} file '{original_name}' is not a recognized or valid image."
            )
        except Exception as e:
            logger.error(f"Failed to prepare {label} image: {e}")
            raise FingerprintServiceError(
                f"Failed to process {label} image '{original_name}': {str(e)}"
            )

    def _run_mindtct(self, input_image: Path, output_prefix: Path, label: str) -> Tuple[Path, int]:
        """
        Execute the NBIS MINDTCT tool to extract minutiae points into an .xyt file.
        Command format: mindtct <input_image> <output_prefix>
        Returns:
            Tuple of (xyt_file_path, minutiae_count)
        """
        mindtct_exec, is_wsl = self._resolve_executable("MINDTCT", self.mindtct_cmd)

        if is_wsl:
            wsl_input = self._to_wsl_path(input_image)
            wsl_out = self._to_wsl_path(output_prefix)
            cmd = ["wsl", "-e", mindtct_exec, wsl_input, wsl_out]
        else:
            cmd = [mindtct_exec, str(input_image), str(output_prefix)]
        logger.info(f"Running MINDTCT for {label}: {' '.join(cmd)}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.EXECUTION_TIMEOUT,
                check=False  # Handled manually below for descriptive errors
            )
        except subprocess.TimeoutExpired:
            raise FingerprintServiceError(
                f"MINDTCT minutiae extraction timed out after {self.EXECUTION_TIMEOUT}s for {label} fingerprint."
            )
        except Exception as e:
            logger.error(f"Error running MINDTCT for {label}: {e}")
            raise FingerprintServiceError(f"Failed to execute MINDTCT for {label}: {str(e)}")

        if result.returncode != 0:
            err_msg = (result.stderr or result.stdout or f"Exit code {result.returncode}").strip()
            logger.error(f"MINDTCT failed on {label} image (code {result.returncode}): {err_msg}")
            raise FingerprintServiceError(
                f"MINDTCT minutiae extraction failed on {label} image: {err_msg}"
            )

        # Expected minutiae file created by MINDTCT: <output_prefix>.xyt
        expected_xyt = Path(f"{output_prefix}.xyt")
        if not expected_xyt.is_file():
            # Check if MINDTCT created output in current working dir or similar
            alt_xyt = input_image.parent / f"{output_prefix.name}.xyt"
            if alt_xyt.is_file():
                expected_xyt = alt_xyt
            else:
                raise FingerprintServiceError(
                    f"MINDTCT did not generate the required minutiae file (.xyt) for {label} image. "
                    "The image may lack identifiable fingerprint ridge detail."
                )

        # Count minutiae points in the .xyt file
        try:
            lines = expected_xyt.read_text(encoding="utf-8", errors="ignore").strip().splitlines()
            minutiae_count = len([line for line in lines if line.strip() and not line.strip().startswith("#")])
        except Exception as e:
            logger.warning(f"Could not count minutiae lines for {label}: {e}")
            minutiae_count = 0

        logger.info(f"MINDTCT generated {expected_xyt.name} with {minutiae_count} minutiae points.")
        return expected_xyt, minutiae_count

    def _run_bozorth3(self, ref_xyt: Path, probe_xyt: Path) -> int:
        """
        Execute the NBIS BOZORTH3 tool to compare two minutiae .xyt files.
        Command format: bozorth3 <ref_xyt> <probe_xyt>
        Returns:
            Integer match score (>= 0)
        """
        bozorth3_exec, is_wsl = self._resolve_executable("BOZORTH3", self.bozorth3_cmd)

        if is_wsl:
            wsl_ref = self._to_wsl_path(ref_xyt)
            wsl_probe = self._to_wsl_path(probe_xyt)
            cmd = ["wsl", "-e", bozorth3_exec, wsl_ref, wsl_probe]
        else:
            cmd = [bozorth3_exec, str(ref_xyt), str(probe_xyt)]
        logger.info(f"Running BOZORTH3: {' '.join(cmd)}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.EXECUTION_TIMEOUT,
                check=False
            )
        except subprocess.TimeoutExpired:
            raise FingerprintServiceError(
                f"BOZORTH3 matching timed out after {self.EXECUTION_TIMEOUT}s."
            )
        except Exception as e:
            logger.error(f"Error executing BOZORTH3: {e}")
            raise FingerprintServiceError(f"Failed to execute BOZORTH3: {str(e)}")

        if result.returncode != 0:
            err_msg = (result.stderr or result.stdout or f"Exit code {result.returncode}").strip()
            logger.error(f"BOZORTH3 failed (code {result.returncode}): {err_msg}")
            raise FingerprintServiceError(f"BOZORTH3 comparison failed: {err_msg}")

        # Parse the numeric BOZORTH3 score from stdout
        raw_output = result.stdout.strip()
        logger.info(f"BOZORTH3 raw output: {raw_output}")

        score = self._parse_bozorth3_score(raw_output)
        return score

    @staticmethod
    def _parse_bozorth3_score(stdout_text: str) -> int:
        """
        Robustly parse the integer match score from BOZORTH3 stdout.
        BOZORTH3 outputs a single integer (e.g. '67' or '0') or tab/space separated line.
        """
        if not stdout_text:
            raise FingerprintServiceError("BOZORTH3 returned empty output.")

        # Find first integer match in stdout
        match = re.search(r"^\s*(\d+)", stdout_text, re.MULTILINE)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                pass

        # Fallback regex search for any integer
        fallback_match = re.search(r"\b(\d+)\b", stdout_text)
        if fallback_match:
            try:
                return int(fallback_match.group(1))
            except ValueError:
                pass

        raise FingerprintServiceError(
            f"Unexpected output from BOZORTH3 (could not parse numeric score): '{stdout_text}'"
        )

    def compare_fingerprints(
        self,
        reference_file: FileStorage,
        probe_file: FileStorage
    ) -> Dict[str, Any]:
        """
        Execute full one-to-one fingerprint verification:
        1. Validate inputs
        2. Create unique temporary directory
        3. Save and prepare images
        4. Run MINDTCT on reference image -> ref.xyt
        5. Run MINDTCT on probe image -> probe.xyt
        6. Run BOZORTH3 on ref.xyt and probe.xyt -> score
        7. Evaluate score >= threshold -> MATCH or NO MATCH
        8. Clean up all temporary files in finally block
        """
        # Validate inputs
        if not reference_file or not reference_file.filename:
            raise FingerprintServiceError("Reference fingerprint file is missing.")
        if not probe_file or not probe_file.filename:
            raise FingerprintServiceError("Fingerprint to verify (probe) is missing.")

        if not self.is_allowed_file(reference_file.filename):
            raise FingerprintServiceError(
                f"Unsupported format for Reference image: '{reference_file.filename}'. "
                f"Supported: {', '.join(sorted(self.ALLOWED_EXTENSIONS)).upper()}"
            )
        if not self.is_allowed_file(probe_file.filename):
            raise FingerprintServiceError(
                f"Unsupported format for Probe image: '{probe_file.filename}'. "
                f"Supported: {', '.join(sorted(self.ALLOWED_EXTENSIONS)).upper()}"
            )

        # Temporary working directory lifecycle
        temp_dir_obj = tempfile.TemporaryDirectory(prefix="fp_match_")
        temp_dir = Path(temp_dir_obj.name)

        try:
            logger.info(f"Created temporary workspace at {temp_dir}")

            # Step 1: Prepare and normalize images
            ref_prepared = self._prepare_image(reference_file, "reference", temp_dir)
            probe_prepared = self._prepare_image(probe_file, "probe", temp_dir)

            # Step 2: Run MINDTCT on reference image
            ref_prefix = temp_dir / "ref_out"
            ref_xyt, ref_minutiae_count = self._run_mindtct(ref_prepared, ref_prefix, "Reference")

            # Step 3: Run MINDTCT on probe image
            probe_prefix = temp_dir / "probe_out"
            probe_xyt, probe_minutiae_count = self._run_mindtct(probe_prepared, probe_prefix, "Probe")

            # Step 4: Run BOZORTH3 on minutiae files
            score = self._run_bozorth3(ref_xyt, probe_xyt)

            # Step 5: Make decision based on threshold
            decision = "MATCH" if score >= self.threshold else "NO MATCH"

            logger.info(
                f"Comparison finished: Score={score}, Threshold={self.threshold}, Decision={decision}"
            )

            return {
                "success": True,
                "score": score,
                "threshold": self.threshold,
                "decision": decision,
                "details": {
                    "reference_minutiae": ref_minutiae_count,
                    "probe_minutiae": probe_minutiae_count,
                    "reference_filename": reference_file.filename,
                    "probe_filename": probe_file.filename
                }
            }

        finally:
            # Ensure complete cleanup of all temporary images and generated files
            try:
                temp_dir_obj.cleanup()
                logger.info(f"Temporary workspace {temp_dir} cleaned up successfully.")
            except Exception as cleanup_err:
                logger.warning(f"Error during temp directory cleanup: {cleanup_err}")
