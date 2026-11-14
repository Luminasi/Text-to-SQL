import asyncio
import time

async def await_test(a:str):
    time.sleep(1)
    print(f"await_test end {a}")

async def run_serial():
    start_time = time.time()
    await await_test("a")
    await await_test("b")
    await await_test("c")
    print(f"main end {time.time() - start_time}")


async def run_gather():
    start_time = time.time()
    await asyncio.gather(await_test("a"), await_test("b"), await_test("c"))
    print(f"run_gather end {time.time() - start_time}")

async def run_timeout():
    start_time = time.time()
    try:
        await asyncio.wait_for(await_test("a"), timeout=0.5)
        print(f"timeout end {time.time() - start_time}")
    except asyncio.TimeoutError:
        print("timeout error")

asyncio.run(run_serial())
asyncio.run(run_gather())
asyncio.run(run_timeout())