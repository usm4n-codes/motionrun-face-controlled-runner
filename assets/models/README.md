# Local face model

Run `python setup_face.py` from the project root to download and verify
`face_landmarker.task` here. The binary is excluded from Git.

The game worker, standalone preview, and setup command share this location.
Paths resolve from the source checkout, so launching from another working
directory does not change which model is used.

Set `MOTIONRUN_MODEL_PATH` to an absolute file path to override the location.
Use this override when installing a wheel rather than using a source checkout.
No webcam images or recordings are stored here.
