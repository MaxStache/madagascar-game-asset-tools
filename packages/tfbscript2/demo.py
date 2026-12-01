from tfbscript2.opcontext import OpContext

with open("packages/tfbscript2/example_scripts/MusicMaster.ai", "rb") as f:
    data = f.read()

ctx = OpContext()
ret = ctx.Load("TFB Script", data)