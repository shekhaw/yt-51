import os
import vapoursynth as vs

core = vs.core
clip = video_in  # noqa: F821 (provided by mpv's VapourSynth filter)
src_fps = float(globals().get("container_fps", 30.0) or 30.0)

# Only interpolate videos below 45 fps (24/30fps -> 48fps); pass native 50/60 fps streams straight through.
if src_fps < 45.0:
    model_dir = os.path.join(
        os.path.dirname(vs.__file__),
        "plugins",
        "models",
        "rife-v4.12_ensembleFalse",
    )
    orig_fmt = clip.format
    fps_num = max(1, round(src_fps * 1000))
    rgb = core.std.AssumeFPS(clip, fpsnum=fps_num, fpsden=1000)
    rgb = core.resize.Bicubic(rgb, format=vs.RGBS, matrix_in_s="709")
    interp = core.rife.RIFE(
        rgb,
        model_path=model_dir,
        fps_num=48,
        fps_den=1,
        gpu_id=0,
        gpu_thread=2,
        uhd=1 if clip.width > 1920 else 0,
        sc=1,
    )
    clip = core.resize.Bicubic(interp, format=orig_fmt.id, matrix_s="709")

clip.set_output()
