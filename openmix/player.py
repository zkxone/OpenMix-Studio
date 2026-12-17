import sounddevice as sd


class Player:
    def __init__(self):
        self.audio = None
        self.rate = 1
        self.frame = 0
        self.stream = None

    def pause(self):
        if self.stream:
            self.stream.close()
            self.stream = None

    def clear(self):
        self.pause()
        self.audio = None
        self.frame = 0

    def play(self):
        if self.frame >= len(self.audio):
            self.frame = 0
        self.pause()
        self.stream = sd.OutputStream(
            samplerate=self.rate,
            channels=self.audio.shape[1],
            callback=self.fill,
            dtype="float32",
        )
        self.stream.start()

    def fill(self, out, frames, time, status):
        i = self.frame
        chunk = self.audio[i : i + frames]
        out.fill(0)
        out[: len(chunk)] = chunk
        if self.frame == i:
            self.frame += len(chunk)
        if len(chunk) < frames:
            raise sd.CallbackStop
