#include "CombatSystem.h"

bool AttackDummy(Weapon& W, TrainingDummy& D) {
    if (!Fire(W)) return false;

    DamageDummy(D, 25);
    return true;
}