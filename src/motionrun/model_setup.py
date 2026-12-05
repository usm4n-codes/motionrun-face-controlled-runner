"""Download Google's model bundle linked by the official MediaPipe docs."""
import hashlib
import io
from .paths import MODEL_PATH
import urllib.request
import zipfile

MODEL_URL = "https://huggingface.co/litert-community/MediaPipe-FaceLandmarker/resolve/main/face_landmarker.task"
MODEL_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"


def validate_model(data):
    if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
        raise ValueError("Unexpected model checksum; verify the source before replacing the model")
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        if not any(name.endswith(".tflite") for name in bundle.namelist()):
            raise ValueError("Downloaded file is not a Face Landmarker model bundle")
        if bundle.testzip() is not None:
            raise ValueError("Model bundle is corrupt")


def main():
    if MODEL_PATH.exists():
        data = MODEL_PATH.read_bytes()
        validate_model(data)
        print(f"Model already available: {MODEL_PATH}")
    else:
        print("Downloading the official Face Landmarker model bundle...")
        request = urllib.request.Request(MODEL_URL, headers={"User-Agent": "MotionRun-setup"})
        with urllib.request.urlopen(request, timeout=45) as response:
            data = response.read(20 * 1024 * 1024 + 1)
        if len(data) > 20 * 1024 * 1024:
            raise ValueError("Unexpected model size")
        validate_model(data)
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporary = MODEL_PATH.with_suffix(".task.download")
        temporary.write_bytes(data)
        temporary.replace(MODEL_PATH)
        print(f"Saved model: {MODEL_PATH}")
    print("SHA256:", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
