"""OR-03 original public API checks; never access network."""
import asyncio
import importlib
import json
import sys
import traceback

FAMILIES={"httpx/anyio","httpx/httpcore","httpx/sniffio","typer/click"}

def require(value):
    if not value:
        raise AssertionError("Public API check failed")

def probe(family,kind):
    if family not in FAMILIES or kind not in {"import","api"}:raise ValueError("Invalid probe")
    modules=[importlib.import_module(p) for p in family.split("/")]
    if kind=="import":return
    if family=="httpx/httpcore":
        httpx,httpcore=modules
        with httpcore.ConnectionPool(max_connections=2) as pool:
            require(pool.connections==[])
        with httpx.Client(transport=httpx.MockTransport(lambda request:httpx.Response(201,text=request.url.path))) as client:
            response=client.get("https://example.invalid/or03")
            require(response.status_code==201 and response.text=="/or03")
    elif family=="httpx/anyio":
        httpx,anyio=modules
        async def request():
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req:httpx.Response(202,text="checked"))) as client:
                r=await client.get("https://example.invalid/check")
                return r.status_code,r.text
        require(anyio.run(request)==(202,"checked"))
    elif family=="httpx/sniffio":
        httpx,sniffio=modules
        async def request():
            require(sniffio.current_async_library()=="asyncio")
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req:httpx.Response(203,text="local"))) as client:
                r=await client.get("https://example.invalid/local")
                return r.status_code,r.text
        require(asyncio.run(request())==(203,"local"))
    elif family=="typer/click":
        typer,click=modules
        from typer.testing import CliRunner
        app=typer.Typer()
        @app.command()
        def report(name:str):
            typer.echo("hello "+name)
        result=CliRunner().invoke(app,["world"])
        if result.exception is not None:raise result.exception
        require(result.exit_code==0 and result.stdout.strip()=="hello world")
        require(click.Command("test").name=="test")

def main():
    try:
        probe(sys.argv[1],sys.argv[2])
        result={"status":"pass"}
    except Exception as e:
        frames=traceback.extract_tb(e.__traceback__)
        result={"status":"fail","exception":type(e).__name__,"message":str(e)[:240],
                "frames":[{"file":f.filename.split("/")[-1],"line":f.lineno,"function":f.name} for f in frames[-4:]]}
    print("OR03_PROBE "+json.dumps(result,ensure_ascii=True))
    return 0 if result["status"]=="pass" else 1
if __name__=="__main__":raise SystemExit(main())
