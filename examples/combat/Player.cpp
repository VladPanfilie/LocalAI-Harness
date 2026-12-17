#include "Player.h"

void UpdatePlayer(Player& P, float DeltaTime) {
    if (P.IsSprinting && P.Stamina > 0.0f) {
        P.Stamina -= 20.0f * DeltaTime;
        if (P.Stamina <= 0.0f) {
            P.Stamina = 0.0f;
            P.IsSprinting = false;
        }
    } else {
        P.Stamina += 10.0f * DeltaTime;
        if (P.Stamina > 100.0f) P.Stamina = 100.0f;
    }
}
