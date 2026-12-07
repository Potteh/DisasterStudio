import subprocess
import imageio_ffmpeg

ENCODERS=('h264_nvenc','h264_amf','h264_qsv','libx264')
PRESETS={'Fast':('veryfast','p3','speed','fast'),'Balanced':('veryfast','p4','balanced','medium'),'Quality':('medium','p6','quality','slow')}

def options(encoder, bitrate, fps, preset='Balanced', mode='CBR', keyframe=2):
    i=ENCODERS.index(encoder)
    quality=PRESETS[preset][(1,2,3,0)[i]]
    args=['-c:v',encoder,'-pix_fmt','yuv420p','-b:v',f'{bitrate}k','-maxrate',f'{bitrate}k','-bufsize',f'{bitrate*2}k','-g',str(round(fps*keyframe))]
    args+=['-quality' if encoder=='h264_amf' else '-preset',quality]
    if encoder=='libx264':
        args+=['-tune','zerolatency']
        if mode=='CBR':args+=['-minrate',f'{bitrate}k','-x264-params','nal-hrd=cbr:force-cfr=1']
    elif encoder=='h264_nvenc':args+=['-rc','cbr' if mode=='CBR' else 'vbr']
    elif encoder=='h264_amf':args+=['-rc','cbr' if mode=='CBR' else 'vbr_peak']
    elif mode=='CBR':args+=['-minrate',f'{bitrate}k']
    return args

def probe(encoder, params, bitrate, preset, mode, keyframe):
    w,h,fps=params
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-f','lavfi','-i',f'color=black:s={w}x{h}:r={fps}','-frames:v','8']+options(encoder,bitrate,fps,preset,mode,keyframe)+['-f','null','-']
    try:
        p=subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=12,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return p.returncode==0
    except (OSError,subprocess.TimeoutExpired):return False

def choose(requested, params, bitrate, preset, mode, keyframe, fallback=True):
    candidates=list(ENCODERS) if requested=='Auto' else [requested]
    if requested!='Auto' and fallback and requested!='libx264':candidates.append('libx264')
    for encoder in candidates:
        if probe(encoder,params,bitrate,preset,mode,keyframe):return encoder
    raise RuntimeError('No compatible encoder passed the local test')
