import tempfile, unittest, pathlib
import numpy as np
from tonescope.dsp import Detector,generate,save_wav,decode_wav,FREQS
class DSPTests(unittest.TestCase):
    def decode(self,x,rate=48000,block=733):
        d=Detector(rate); events=[]
        for i in range(0,len(x),block):events+=d.feed(x[i:i+block])
        events+=d.finish(); return ''.join(e.key for e in events)
    def test_all_keys(self):self.assertEqual(self.decode(generate('123A456B789C*0#D')),'123A456B789C*0#D')
    def test_repeat(self):self.assertEqual(self.decode(generate('10001##AA')),'10001##AA')
    def test_rates(self):
        for rate in (8000,16000,44100,48000):self.assertEqual(self.decode(generate('123#D',rate),rate),'123#D')
    def test_noise(self):
        rng=np.random.default_rng(2);x=generate('1234');self.assertEqual(self.decode(x+rng.normal(0,.035,len(x))),'1234')
    def test_single_tone(self):
        t=np.arange(48000)/48000;self.assertEqual(self.decode(.5*np.sin(2*np.pi*770*t)),'')
    def test_silence_noise(self):self.assertEqual(self.decode(np.random.default_rng(3).normal(0,.1,48000)),'')
    def test_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'test.wav';save_wav(p,generate('10001#'),48000);self.assertEqual(''.join(e.key for e in decode_wav(p)),'10001#')
    def test_short_tones(self):self.assertEqual(self.decode(generate('1234',tone_ms=20)),'')
if __name__=='__main__':unittest.main()
