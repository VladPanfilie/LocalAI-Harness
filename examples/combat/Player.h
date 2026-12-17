#pragma once

struct Player {
    float Health = 100.0f;
    float Stamina = 100.0f;
    bool IsSprinting = false;
};

void UpdatePlayer(Player& P, float DeltaTime);
