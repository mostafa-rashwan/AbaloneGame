// Short tones made with the Web Audio API, so there are no sound files.

let audio = null;
let muted = localStorage.getItem("muted") === "yes";

function tone(type, from, to, duration, volume, delay = 0) {
  if (muted) return;
  audio ??= new AudioContext();
  const start = audio.currentTime + delay;
  const oscillator = audio.createOscillator();
  const gain = audio.createGain();
  oscillator.type = type;
  oscillator.frequency.setValueAtTime(from, start);
  oscillator.frequency.linearRampToValueAtTime(to, start + duration);
  gain.gain.setValueAtTime(volume, start);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
  oscillator.connect(gain).connect(audio.destination);
  oscillator.start(start);
  oscillator.stop(start + duration);
}

const SOUNDS = {
  select: () => tone("sine", 520, 620, 0.1, 0.12),
  refuse: () => tone("square", 160, 120, 0.12, 0.08),
  move: () => tone("triangle", 300, 180, 0.18, 0.2),
  capture: () => tone("sawtooth", 180, 60, 0.3, 0.2),
  win: () => [523, 659, 784, 1047].forEach((note, i) => tone("sine", note, note, 0.25, 0.18, i * 0.1)),
  lose: () => [392, 330, 262].forEach((note, i) => tone("triangle", note, note, 0.3, 0.18, i * 0.15)),
};

const soundButton = document.getElementById("sound");

function showSoundState() {
  soundButton.textContent = muted ? "Sound: off" : "Sound: on";
}

soundButton.addEventListener("click", () => {
  muted = !muted;
  localStorage.setItem("muted", muted ? "yes" : "no");
  showSoundState();
});
showSoundState();
