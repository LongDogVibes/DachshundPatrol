"""Headless smoke test: auto-plays a few seconds of Dachshund Patrol."""
import os, sys, time, threading
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import game

g = game.Game()
errors = []

def quitter():
    time.sleep(6)
    pygame.event.post(pygame.event.Event(pygame.QUIT))

def jumper():
    for _ in range(40):
        time.sleep(0.15)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP))
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_x))

# Start the loop, but pre-load near stage clear to exercise transition
g.distance = g.stage.target_distance - 200
t1 = threading.Thread(target=quitter, daemon=True)
t2 = threading.Thread(target=jumper, daemon=True)
t1.start(); t2.start()

try:
    g.run()
    print("SMOKE OK — exited cleanly")
except Exception as e:
    import traceback; traceback.print_exc()
    sys.exit(1)