import os
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
import game

g = game.Game()
g.state = "playing"
for i in range(5):
    assert g.stage_idx == i, f"expected stage {i}, got {g.stage_idx}"
    g.distance = g.stage.target_distance - 10
    for _ in range(300):
        g.update_playing()
        if g.state in ("stage_clear", "win"):
            break
    assert g.state in ("stage_clear", "win"), f"stage {i}: state={g.state}"
    if g.state == "stage_clear":
        assert g.clear_timer > 0
        g.state = "playing"
        g.stage_idx += 1
        g.reset_stage()
print("stage progression OK ->", g.state)