# Model yang dibundel

## face_detection_yunet_2023mar.onnx (YuNet)

Detektor wajah untuk Smart Crop (`app/pipeline.py`, `_yunet_detector`), dimuat lewat `cv2.FaceDetectorYN`
yang ada di OpenCV 4.8+ dan OpenCV 5. Dibundel supaya clone bersih, demo, dan Docker langsung punya deteksi
wajah tanpa unduhan. Bila file ini hilang atau gagal dimuat, Smart Crop tetap jalan memakai rantai cadangan
(badan → gerak kepala → saliency → tengah frame).

| | |
|---|---|
| Sumber resmi | https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet |
| URL unduhan | https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx |
| Ukuran | 232.589 byte |
| SHA-256 | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` (sama dengan pointer Git LFS di opencv_zoo) |
| Lisensi | MIT, Copyright (c) 2020 Shiqi Yu — teks lengkap di [`LICENSE-face_detection_yunet`](LICENSE-face_detection_yunet) |
| Asal model | https://github.com/ShiqiYu/libfacedetection.train |

Jangan ganti file ini tanpa memperbarui hash di atas dan di `tests/test_yunet_bundle.py`.
