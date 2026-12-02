import carseour

print("carseour module:", carseour)
print("carseour file:", getattr(carseour, "__file__", "unknown"))

print("\nPublic attributes in carseour:")
print([a for a in dir(carseour) if not a.startswith("_")])

print("\nTrying carseour.snapshot() ...")

try:
    game = carseour.snapshot()
except Exception as e:
    print("ERROR calling carseour.snapshot():", repr(e))
    raise

print("type(game):", type(game))
print("game class:", type(game).__name__)

print("\nPublic attributes in game object:")
attrs = [a for a in dir(game) if not a.startswith("_")]
print("count:", len(attrs))

for name in attrs:
    try:
        value = getattr(game, name)
    except Exception as e:
        print(f"{name}: <error: {e!r}>")
        continue

    if isinstance(value, bytes):
        try:
            value = value.decode("utf-8", errors="replace").rstrip("\x00")
        except Exception:
            pass

    print(f"{name}: {type(value).__name__} = {value!r}")