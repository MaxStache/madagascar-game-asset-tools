from tfbscript2.opcontext import OpContext

SCRIPT = "mutiny/838_ME_DartBoard"

with open(f"packages/tfbscript2/example_scripts/{SCRIPT}.ai", "rb") as f:
    data = f.read()

ctx = OpContext()
ret = ctx.Load("SCRIPT", data)
