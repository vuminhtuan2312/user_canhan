/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Many2ManyBinaryField } from "@web/views/fields/many2many_binary/many2many_binary_field";
import { useService } from "@web/core/utils/hooks";
import { useRef, useState, onWillDestroy } from "@odoo/owl";
import { useFileUploader } from "@web/core/utils/files";

export class Many2ManyBinaryCamera extends Many2ManyBinaryField {
    setup() {
        super.setup();
        this.uploadFiles = useFileUploader();
        this.cameraInputImage = useRef("cameraInputImage");
        this.videoRef = useRef("videoPreview");
        this.canvasRef = useRef("canvasPreview");
        this.state = useState({
            showCamera: false,
            isRecording: false,
            recordingTime: 0,
            facingMode: 'environment', // Mặc định camera sau
            previewImageId: null, // Lưu ID ảnh để phóng to
        });
        
        this.stream = null;
        this.mediaRecorder = null;
        this.recordedChunks = [];
        this.holdTimer = null;
        this.maxDurationTimer = null;
        this.timerInterval = null;
        this.renderLoopId = null;

        onWillDestroy(() => {
            this.closeCamera();
        });
    }

    static template = "ps_search_one2many_many2many.Many2ManyBinaryCamera";

    openPreview(resId) {
        this.state.previewImageId = resId;
    }

    closePreview() {
        this.state.previewImageId = null;
    }

    async openWebCamera(ev) {
        if (ev) ev.preventDefault();
        this.state.showCamera = true;
        await this.startCamera();
    }

    closeCamera() {
        this.stopCameraStream();
        cancelAnimationFrame(this.renderLoopId);
        this.state.showCamera = false;
        this.clearTimers();
        if (this.state.isRecording) {
            this.state.isRecording = false;
        }
    }

    async switchFaceMode() {
        this.state.facingMode = this.state.facingMode === 'environment' ? 'user' : 'environment';
        this.stopCameraStream();
        cancelAnimationFrame(this.renderLoopId);
        await this.startCamera();
    }

    async startCamera() {
        if (this.stream) this.stopCameraStream();
        
        // Kiểm tra trình duyệt có hỗ trợ WebRTC API ở domain này không
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            this.notification.add('Bảo mật Trình Duyệt: Tính năng Camera Tùy chỉnh (có Watermark) yêu cầu website phải chạy trên HTTPS (SSL) hoặc localhost. Hệ thống sẽ chuyển sang dùng Camera Native (Bản gốc, không Watermark).', {
                title: 'Lỗi bảo mật WebRTC',
                type: 'warning',
            });
            this.closeCamera();
            // Fallback sang native camera input
            if (this.cameraInputImage.el) this.cameraInputImage.el.click();
            return;
        }

        let stream = null;
        // Ràng buộc camera chuẩn chung:
        // Yêu cầu phân giải HD (720p) thay vì Full HD. Full HD trên iPhone khi kết hợp captureStream sẽ gây quá tải bộ mã hóa
        // dẫn đến hiện tượng vỡ khối (pixelated) và file quá to làm upload rất chậm.
        const constraintHQ = { video: { facingMode: this.state.facingMode, width: { ideal: 1280, min: 720 } }, audio: true };
        // Fallback: Loại bỏ facingMode vì 1 số điện thoại Android cũ không hiểu "environment" gây từ chối cấp quyền trực tiếp!
        const constraintFallback = { video: true, audio: true };
        const constraintVideoOnly = { video: true, audio: false };
        
        try {
            stream = await navigator.mediaDevices.getUserMedia(constraintHQ);
        } catch (e1) {
            try {
                stream = await navigator.mediaDevices.getUserMedia(constraintFallback);
            } catch (e2) {
                try {
                    // Fallback thử không xin quyền audio (nhiều máy tính bảng/mobile chặn do không có mic tương thích)
                    stream = await navigator.mediaDevices.getUserMedia(constraintVideoOnly);
                } catch (e3) {
                    const errName = e3.name || e3.message || 'Unknown Error';
                    let hint = "";
                    if (errName === 'NotAllowedError' || errName.includes('Permission denied')) {
                        hint = " (Trình duyệt đã bị TỪ CHỐI quyền Camera. Vui lòng mở Cài đặt trang web trên trình duyệt để cấp lại quyền cho trang này!)";
                    }
                    this.notification.add(`Trình duyệt chặn Camera: ${errName}${hint}. Đang mở qua trình mặc định...`, { type: 'danger' });
                    this.closeCamera();
                    if (this.cameraInputImage.el) this.cameraInputImage.el.click();
                    return;
                }
            }
        }
        
        this.stream = stream;
        this.state.showCamera = true; // Render DOM ngay sau khi có quyền
        
        const attachStream = () => {
            if (this.videoRef.el && this.canvasRef.el) {
                this.videoRef.el.srcObject = this.stream;
                
                // Khi video đã load metadata xong, setup canvas
                this.videoRef.el.onloadedmetadata = () => {
                    // Cập nhật lại kích thước Canvas mỗi khi xoay màn hình dựa trên tỷ lệ video thực
                    const updateCanvasSize = () => {
                        if (this.canvasRef.el && this.videoRef.el) {
                            let rW = this.videoRef.el.videoWidth;
                            let rH = this.videoRef.el.videoHeight;

                            if (this.stream) {
                                try {
                                    const track = this.stream.getVideoTracks()[0];
                                    const settings = track.getSettings();
                                    if (settings.width && settings.width > 0) rW = settings.width;
                                    if (settings.height && settings.height > 0) rH = settings.height;
                                } catch (e) {
                                    // Bỏ qua lỗi track settings
                                }
                            }
                            
                            // Đảm bảo không bị 0
                            if (rW > 0 && rH > 0) {
                                // Giới hạn kích thước tối đa là 1280 (HD) để chống kiệt sức bộ mã hóa video trên iOS Safari.
                                // Nếu cố tình nhét 1920x1080, iOS sẽ quay ra file vỡ nát hạt pixel.
                                const MAX_DIM = 1280;
                                if (rW > MAX_DIM || rH > MAX_DIM) {
                                    const ratio = Math.min(MAX_DIM / rW, MAX_DIM / rH);
                                    rW = Math.round(rW * ratio);
                                    rH = Math.round(rH * ratio);
                                }
                                
                                this.canvasRef.el.width = rW;
                                this.canvasRef.el.height = rH;
                            } else {
                                // Nếu chưa có width thực thì gán mặc định rỗng tạm
                                this.canvasRef.el.width = 1280;
                                this.canvasRef.el.height = 720;
                                // Thử lấy lại sau
                                setTimeout(updateCanvasSize, 200);
                            }
                        }
                    };
                    updateCanvasSize();
                    // Lắng nghe sự kiện xoay để sửa Canvas
                    window.addEventListener('resize', updateCanvasSize);
                    
                    // Bắt đầu vòng lặp vẽ
                    this.renderLoop();
                    
                    // Bổ sung bắt buộc cho iOS Safari/WebKit: Cố gắng start video DOM
                    const playPromise = this.videoRef.el.play();
                    if (playPromise !== undefined) {
                        playPromise.catch(e => {
                            console.warn("Auto-play was prevented. Muted & playsinline might be missing.", e);
                        });
                    }
                };
            } else if (this.state.showCamera) {
                setTimeout(attachStream, 50);
            }
        };
        attachStream();
    }
    
    // Draw Video to Canvas, Overlay Text
    renderLoop() {
        if (!this.state.showCamera || !this.videoRef.el || !this.canvasRef.el || !this.stream) return;
        
        const video = this.videoRef.el;
        const canvas = this.canvasRef.el;
        const ctx = canvas.getContext('2d');
        
        if (video.readyState >= 2) {
            // Draw video frame
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            
            // Format datetime: dd/mm/yyyy hh:mm:ss
            const now = new Date();
            const dateStr = now.toLocaleDateString('vi-VN');
            const timeStr = now.toLocaleTimeString('vi-VN', { hour12: false });
            const watermarkText = `${timeStr} ${dateStr}`;
            
            // Styling watermark
            const fontSize = Math.max(24, Math.floor(canvas.height * 0.04));
            ctx.font = `bold ${fontSize}px sans-serif`;
            ctx.textAlign = 'right';
            ctx.textBaseline = 'bottom';
            
            const padding = fontSize;
            const x = canvas.width - padding;
            const y = canvas.height - padding;
            
            // Draw text stroke (shadow)
            ctx.strokeStyle = 'black';
            ctx.lineWidth = Math.max(3, Math.floor(fontSize * 0.15));
            ctx.strokeText(watermarkText, x, y);
            
            // Draw text fill
            ctx.fillStyle = 'white';
            ctx.fillText(watermarkText, x, y);
        }
        
        this.renderLoopId = requestAnimationFrame(() => this.renderLoop());
    }

    stopCameraStream() {
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.stream = null;
        }
    }

    clearTimers() {
        clearTimeout(this.holdTimer);
        clearTimeout(this.maxDurationTimer);
        clearInterval(this.timerInterval);
    }

    onPointerDownBtn(ev) {
        if (ev.button && ev.button !== 0) return; // Bỏ qua nếu không phải click chuột trái / touch
        
        this.clearTimers();
        // Nhấn giữ 800ms -> bắt đầu quay video
        this.holdTimer = setTimeout(() => {
            this.startRecording();
        }, 800);
    }

    onPointerUpBtn(ev) {
        if (ev.type !== 'pointercancel' && ev.button && ev.button !== 0) return;
        
        clearTimeout(this.holdTimer);
        
        if (this.state.isRecording) {
            this.stopRecording();
        } else {
            // Nếu thời gian giữ < 800ms thì thực hiện chụp ảnh
            if (ev.type !== 'pointercancel' && ev.type !== 'pointerout') {
                this.takePhoto();
            }
        }
    }

    takePhoto() {
        if (!this.canvasRef.el) return;
        
        // Export Canvas (đã có video frame + watermark) sang dạng ảnh
        this.canvasRef.el.toBlob(async (blob) => {
            if (blob) {
                const newFilename = `camera_capture_${Date.now()}.jpg`;
                const file = new File([blob], newFilename, { type: "image/jpeg" });
                await this.onFileUploaded([file]);
                this.closeCamera();
            }
        }, "image/jpeg", 0.95);
    }

    startRecording() {
        if (!this.stream || !this.canvasRef.el) return;
        this.recordedChunks = [];
        
        // Tạo MediaStream từ thẻ Canvas mang theo video frames + watermark
        // Tối ưu: Hạ xuống 24fps (chuẩn phim) thay vì 30fps để giảm dung lượng mạng.
        const canvasStream = this.canvasRef.el.captureStream(24);
        
        // Gắn thêm luồng Audio từ micro (stream gốc) vào luồng canvas
        const audioTracks = this.stream.getAudioTracks();
        if (audioTracks.length > 0) {
            canvasStream.addTrack(audioTracks[0]);
        }
        
        // Cân bằng cho iPhone: Bitrate 2.5 Mbps (chất lượng HD tiêu chuẩn) thay vì 8 Mbps.
        // Bitrate 8Mbps làm file quay 30s lên tới 30MB khiến tải lên mất tới 7 giây. 2.5 Mbps sẽ chỉ tốn ~1-2s.
        const optsVP8 = { mimeType: 'video/webm; codecs="vp8, opus"', videoBitsPerSecond: 2500000 };
        const optsMP4 = { mimeType: 'video/mp4; codecs="avc1.42E01E, mp4a.40.2"', videoBitsPerSecond: 2500000 };
        const optsDefault = { videoBitsPerSecond: 2500000 };

        try {
            this.mediaRecorder = new MediaRecorder(canvasStream, optsVP8);
        } catch (e) {
            try {
                 this.mediaRecorder = new MediaRecorder(canvasStream, optsMP4);
            } catch (e2) {
                 this.mediaRecorder = new MediaRecorder(canvasStream, optsDefault);
            }
        }

        this.mediaRecorder.ondataavailable = (event) => {
            if (event.data && event.data.size > 0) {
                this.recordedChunks.push(event.data);
            }
        };

        this.mediaRecorder.onstop = async () => {
            const mimeType = this.mediaRecorder.mimeType || 'video/webm';
            const blob = new Blob(this.recordedChunks, { type: mimeType });
            let ext = 'webm';
            if (mimeType.includes('mp4')) ext = 'mp4';
            
            const newFilename = `video_capture_${Date.now()}.${ext}`;
            const file = new File([blob], newFilename, { type: mimeType });
            await this.onFileUploaded([file]);
            this.closeCamera();
        };

        this.mediaRecorder.start();
        this.state.isRecording = true;
        this.state.recordingTime = 0;

        // Cập nhật số giây giao diện
        this.timerInterval = setInterval(() => {
            this.state.recordingTime += 1;
        }, 1000);

        // Max 1 phút theo luật PA2
        this.maxDurationTimer = setTimeout(() => {
            this.stopRecording();
        }, 60000);
    }

    stopRecording() {
        if (this.mediaRecorder && this.state.isRecording) {
            this.mediaRecorder.stop();
            this.state.isRecording = false;
        }
        this.clearTimers();
    }

    async onFileInputChange(ev) {
        if (!ev.target.files || ev.target.files.length === 0) {
            return;
        }

        const filesToUpload = [];
        for (const originalFile of ev.target.files) {
            let ext = 'jpg';
            let prefix = 'camera_capture';
            
            if (originalFile.type) {
                if (originalFile.type.startsWith('video/')) {
                    ext = originalFile.type.split('/')[1];
                    prefix = 'video_capture';
                    if (ext === 'quicktime') ext = 'mov'; // iOS QuickTime video
                } else if (originalFile.type.startsWith('image/')) {
                    ext = originalFile.type.split('/')[1];
                    if (ext === 'jpeg') ext = 'jpg';
                }
            } else if (originalFile.name) {
                // Fallback nếu không có type
                const parts = originalFile.name.split('.');
                if (parts.length > 1) {
                    ext = parts.pop().toLowerCase();
                    if (['mp4', 'mov', 'webm'].includes(ext)) {
                        prefix = 'video_capture';
                    }
                }
            }

            const newFilename = `${prefix}_${Date.now()}.${ext}`;
            const newFile = new File([originalFile], newFilename, { type: originalFile.type });
            filesToUpload.push(newFile);
        }

        if (filesToUpload.length > 0) {
            await this.onFileUploaded(filesToUpload);
        }

        // Reset input
        ev.target.value = "";
    }

    async onFileUploaded(files) {
        const resId = this.props.record.resId;
        const parentVirtualId = this.props.record._virtualId || this.props.record.virtualId;
        const list = this.props.record.data[this.props.name];
        for (const file of files) {
            if (file.error) {
                this.notification.add(file.error, {
                    title: 'Lỗi tải lên',
                    type: 'danger',
                });
                continue;
            }
            try {
                // 1. Upload file lên server an toàn bằng HTTP POST
                const attachmentId = await this.uploadFileToServer(file);
                // 2. Add vào many2many
                if (resId) {
                    await list.addAndRemove({ add: [attachmentId] });
                } else if (parentVirtualId) {
                    await list.addAndRemove({ add: [attachmentId], virtualId: parentVirtualId });
                } else {
                    this.notification.add('Không xác định được record để lưu file!', { type: 'danger' });
                }
            } catch (error) {
                this.notification.add(error.message || 'Có lỗi xảy ra khi tải file lên.', {
                    title: 'Lỗi tải lên',
                    type: 'danger',
                });
            }
        }
    }

    async uploadFileToServer(file) {
        const route = "/web/binary/upload_attachment";
        const params = {
            csrf_token: odoo.csrf_token,
            ufile: [file],
            model: this.props.record.resModel,
            id: this.props.record.resId || 0,
        };
        const parsedFileData = await this.uploadFiles(route, params);
        if (parsedFileData && parsedFileData.length > 0) {
            if (parsedFileData[0].error) {
                throw new Error(parsedFileData[0].error);
            }
            return parsedFileData[0].id;
        }
        throw new Error("Không nhận được phản hồi hợp lệ từ máy chủ");
    }
}

// Lấy đối tượng đăng ký của widget gốc
const many2manyBinaryField = registry.category("fields").get("many2many_binary");

// Đăng ký widget mới
registry.category("fields").add("many2many_binary_camera", {
    ...many2manyBinaryField,
    component: Many2ManyBinaryCamera,
});