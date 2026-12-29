"use strict";
// Reads codes from the camera, or from a photo where the camera is not available.
class Scanner {
  constructor({ video, wasm, onCode, onRepeat }) {
    this.video = video;
    this.onCode = onCode;
    this.onRepeat = onRepeat;
    this.run = 0;
    this.stream = null;
    this.read = new Set(); // read since the last round
    this.resting = new Set(); // just stored, may still lie in front of the camera
    this.restingSeen = 0;
    ZXingWASM.prepareZXingModule({
      overrides: { locateFile: (path, prefix) => (path.endsWith(".wasm") ? wasm : prefix + path) },
    });
  }

  static options = {
    formats: ["EAN13", "EAN8", "UPCA", "ITF14", "Code128", "QRCode"],
    tryHarder: true,
    tryRotate: true,
    maxNumberOfSymbols: 1,
  };

  // Codes read so far only count again after they were out of sight for a moment.
  rest() {
    this.resting = new Set(this.read);
    this.read.clear();
  }

  forget() {
    this.resting.clear();
    this.read.clear();
  }

  stop() {
    this.run++;
    if (this.stream) this.stream.getTracks().forEach((track) => track.stop());
    this.stream = null;
    this.video.srcObject = null;
  }

  // Resolves with the video track, or null if it was stopped in the meantime.
  async start() {
    this.stop();
    const run = this.run;
    if (!navigator.mediaDevices) throw new Error("insecure");
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
    });
    if (run !== this.run) {
      stream.getTracks().forEach((track) => track.stop());
      return null;
    }
    this.stream = stream;
    this.video.srcObject = stream;
    await this.video.play();
    this.restingSeen = Date.now();
    return stream.getVideoTracks()[0];
  }

  async loop() {
    const run = this.run;
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d", { willReadFrequently: true });
    const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
    let last = "";
    while (run === this.run) {
      if (this.video.videoWidth) {
        canvas.width = this.video.videoWidth;
        canvas.height = this.video.videoHeight;
        context.drawImage(this.video, 0, 0);
        const image = context.getImageData(0, 0, canvas.width, canvas.height);
        const [hit] = await ZXingWASM.readBarcodes(image, Scanner.options);
        if (run !== this.run) return;
        const code = hit && hit.isValid ? hit.text : "";
        if (code && this.resting.has(code) && Date.now() - this.restingSeen < 1500) {
          this.restingSeen = Date.now();
          this.onRepeat();
        } else if (code && (code === last || hit.format.startsWith("QRCode"))) {
          // Barcodes count after two equal readings, that catches misreadings.
          if (navigator.vibrate) navigator.vibrate(60);
          this.read.add(code);
          await this.onCode(code);
          last = "";
          if (run === this.run) await pause(2000);
        } else if (code) {
          last = code;
        }
      }
      await pause(80);
    }
  }

  static async readPhoto(file) {
    const [hit] = await ZXingWASM.readBarcodes(file, Scanner.options);
    return hit && hit.isValid ? hit.text : "";
  }
}
