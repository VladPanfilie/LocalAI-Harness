#include "Weapon.h"

bool Fire(Weapon& W) {
    if (W.IsReloading || W.Ammo <= 0) return false;
    W.Ammo -= 1;
    return true;
}

bool StartReload(Weapon& W) {
    if (W.IsReloading || W.Ammo >= 15) return false;
    W.IsReloading = true;
    W.ReloadRemaining = 2.0f;
    return true;
}

void UpdateReload(Weapon& W, float DeltaTime) {
    if (!W.IsReloading) return;
    W.ReloadRemaining -= DeltaTime;
    if (W.ReloadRemaining <= 0.0f) {
        W.Ammo = 15;
        W.ReloadRemaining = 0.0f;
        W.IsReloading = false;
    }
}
