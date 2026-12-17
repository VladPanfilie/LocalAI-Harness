#include "TrainingDummy.h"

void DamageDummy(TrainingDummy& D, int Damage) {
    if (!D.Active || Damage <= 0) return;
    D.Health -= Damage;
    if (D.Health <= 0) {
        D.Health = 0;
        D.Active = false;
        D.RespawnRemaining = 5.0f;
    }
}

void UpdateDummy(TrainingDummy& D, float DeltaTime) {
    if (D.Active) return;
    D.RespawnRemaining -= DeltaTime;
    if (D.RespawnRemaining <= 0.0f) {
        D.Health = 100;
        D.Active = true;
        D.RespawnRemaining = 0.0f;
    }
}
