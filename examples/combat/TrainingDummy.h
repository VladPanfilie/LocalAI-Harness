#pragma once

struct TrainingDummy {
    int Health = 100;
    bool Active = true;
    float RespawnRemaining = 0.0f;
};

void DamageDummy(TrainingDummy& D, int Damage);
void UpdateDummy(TrainingDummy& D, float DeltaTime);
