"""DTMF detection, streaming debounce and PCM WAV utilities (no audio driver required)."""
from dataclasses import dataclass
import math
import wave
import numpy as np

ROWS=(697,770,852,941)
COLS=(1209,1336,1477,1633)
KEYS=('123A','456B','789C','*0#D')
FREQS={k:(ROWS[i],COLS[j]) for i,row in enumerate(KEYS) for j,k in enumerate(row)}

@dataclass(frozen=True)
class Tone:
    key: str
    start: float
    duration: float

class Detector:
    """40 ms analysis / 10 ms hop. Correlate at the eight exact DTMF frequencies.
    Reject weak, ambiguous, single-frequency and excessively imbalanced signals.
    This is a narrowband DFT implementation, not a standards-certified receiver.
    """
    def __init__(self, rate=48000, threshold_db=-42, min_tone_ms=40, min_gap_ms=30):
        if rate < 4000: raise ValueError('Sample rate must be at least 4000 Hz')
        self.rate=rate; self.threshold_db=threshold_db
        self.n=round(rate*.04); self.hop=round(rate*.01)
        self.window=np.hanning(self.n); t=np.arange(self.n)/rate
        self.kernel=np.exp(-2j*np.pi*np.array(ROWS+COLS)[:,None]*t)*self.window
        self.min_on=max(2, math.ceil(min_tone_ms/10)-2)
        self.min_off=max(2, math.ceil(min_gap_ms/10)-1)
        self.buf=np.empty(0,dtype=np.float32); self.pos=0
        self.candidate=None; self.count=0; self.active=None; self.start=0.; self.last=0.; self.misses=0
        self.level=-120.; self.powers=np.zeros(8)
    def classify(self, x):
        x=np.asarray(x,dtype=np.float64); x=x-x.mean()
        rms=np.sqrt(np.mean(x*x)); self.level=20*np.log10(max(rms,1e-6))
        p=np.abs(np.einsum('ij,j->i',self.kernel,x,optimize=False))**2
        self.powers=10*np.log10(np.maximum(p*(2/self.window.sum())**2,1e-12))
        if self.level < self.threshold_db: return None
        a,b=p[:4],p[4:]; i,j=int(a.argmax()),int(b.argmax()); lo,hi=a[i],b[j]
        if min(lo,hi)<=0: return None
        if lo < 4*max(np.delete(a,i)) or hi < 4*max(np.delete(b,j)): return None
        if not .158 <= hi/lo <= 2.512: return None # -8 to +4 dB twist, high relative to low
        # Require both tones together to explain much of the input energy.
        amplitudes=2*np.sqrt([lo,hi])/self.window.sum()
        if np.sum(amplitudes**2)/2 < .60*rms*rms: return None
        return KEYS[i][j]
    def _end(self):
        e=Tone(self.active,max(0.,self.start),max(.01,self.last-self.start))
        self.active=None; self.misses=0
        return e
    def feed(self, samples):
        x=np.asarray(samples,dtype=np.float32).reshape(-1)
        self.buf=np.concatenate((self.buf,x)); out=[]; offset=0
        while len(self.buf)-offset>=self.n:
            k=self.classify(self.buf[offset:offset+self.n]); t=(self.pos+offset+self.n/2)/self.rate
            if k==self.candidate: self.count+=1
            else: self.candidate=k; self.count=1
            if self.active is not None:
                if k==self.active: self.last=t; self.misses=0
                else:
                    self.misses+=1
                    if self.misses>=self.min_off: out.append(self._end())
            if self.active is None and k is not None and self.count>=self.min_on:
                self.active=k; self.start=t-(self.count-1)*self.hop/self.rate; self.last=t; self.misses=0
            offset+=self.hop
        self.buf=self.buf[offset:].copy(); self.pos+=offset
        return out
    def finish(self):
        out=self.feed(np.zeros(self.n+self.hop*self.min_off,dtype=np.float32))
        if self.active is not None: out.append(self._end())
        return out

def generate(sequence, rate=48000, tone_ms=100, gap_ms=70, amplitude=.35):
    if not sequence or any(k not in FREQS for k in sequence): raise ValueError('Use 0–9, A–D, * or #')
    if not 20<=tone_ms<=2000 or not 0<=gap_ms<=2000: raise ValueError('Invalid tone/gap duration')
    n=round(rate*tone_ms/1000); t=np.arange(n)/rate; ramp=min(round(rate*.003),n//2)
    parts=[np.zeros(round(rate*.08),dtype=np.float32)]
    for k in sequence:
        a,b=FREQS[k]; x=amplitude*(np.sin(2*np.pi*a*t)+np.sin(2*np.pi*b*t))
        if ramp: x[:ramp]*=np.linspace(0,1,ramp); x[-ramp:]*=np.linspace(1,0,ramp)
        parts.extend((x.astype(np.float32),np.zeros(round(rate*gap_ms/1000),dtype=np.float32)))
    parts.append(np.zeros(round(rate*.08),dtype=np.float32))
    return np.concatenate(parts)

def save_wav(path, samples, rate):
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(rate)
        f.writeframes((np.clip(samples,-1,1)*32767).astype('<i2').tobytes())

def decode_wav(path, threshold_db=-42):
    with wave.open(str(path),'rb') as f:
        rate, width, channels=f.getframerate(),f.getsampwidth(),f.getnchannels()
        if width not in (1,2,3,4): raise ValueError('Only uncompressed PCM WAV is supported')
        d=Detector(rate,threshold_db); events=[]
        while raw:=f.readframes(8192):
            if width==1: x=(np.frombuffer(raw,np.uint8).astype(np.float32)-128)/128
            elif width==2: x=np.frombuffer(raw,'<i2').astype(np.float32)/32768
            elif width==4: x=np.frombuffer(raw,'<i4').astype(np.float32)/2147483648
            else:
                a=np.frombuffer(raw,np.uint8).reshape(-1,3).astype(np.int32)
                v=a[:,0]|(a[:,1]<<8)|(a[:,2]<<16); x=((v^0x800000)-0x800000).astype(np.float32)/8388608
            # Choose highest-energy channel in each block; avoids phase cancellation in stereo.
            x=x.reshape(-1,channels); x=x[:,int(np.argmax(np.mean(x*x,axis=0)))]
            events.extend(d.feed(x))
        events.extend(d.finish()); return events
