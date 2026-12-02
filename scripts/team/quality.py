"""Quality checker: UTMOSv2 (MIT) predicts how natural each generated line sounds (1-5).
Lines that sound broken get a retake."""
_M = {}


def score(wav):
    try:
        if "m" not in _M:
            import utmosv2
            _M["m"] = utmosv2.create_model(pretrained=True)
        return float(_M["m"].predict(input_path=str(wav)))
    except Exception as e:
        if "warned" not in _M:
            print("WARNING quality check unavailable:", e, flush=True)
            _M["warned"] = True
        return None
