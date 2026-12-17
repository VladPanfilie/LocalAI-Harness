#pragma once

struct Weapon {
    int Ammo = 15;
    bool IsReloading = false;
    float ReloadRemaining = 0.0f;
};

bool Fire(Weapon& W);
bool StartReload(Weapon& W);
void UpdateReload(Weapon& W, float DeltaTime);
