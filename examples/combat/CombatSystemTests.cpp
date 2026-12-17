#include "CombatSystem.h"
#include <cassert>
#include <iostream>

int main() {
    // Normal attack: consumes one ammo and deals 25 damage.
    {
        Weapon W;
        TrainingDummy D;

        bool Attacked = AttackDummy(W, D);

        assert(Attacked);
        assert(W.Ammo == 14);
        assert(D.Health == 75);
        assert(D.Active);
    }

    // Empty weapon: attack fails and dummy is unchanged.
    {
        Weapon W;
        TrainingDummy D;
        W.Ammo = 0;

        bool Attacked = AttackDummy(W, D);

        assert(!Attacked);
        assert(W.Ammo == 0);
        assert(D.Health == 100);
        assert(D.Active);
    }

    // Reloading weapon: attack fails and dummy is unchanged.
    {
        Weapon W;
        TrainingDummy D;
        W.Ammo = 10;
        W.IsReloading = true;
        W.ReloadRemaining = 1.0f;

        bool Attacked = AttackDummy(W, D);

        assert(!Attacked);
        assert(W.Ammo == 10);
        assert(D.Health == 100);
        assert(D.Active);
    }

    // Four successful attacks are lethal and preserve dummy death behavior.
    {
        Weapon W;
        TrainingDummy D;

        assert(AttackDummy(W, D));
        assert(AttackDummy(W, D));
        assert(AttackDummy(W, D));
        assert(AttackDummy(W, D));

        assert(W.Ammo == 11);
        assert(D.Health == 0);
        assert(!D.Active);
        assert(D.RespawnRemaining == 5.0f);
    }

    // Firing at an inactive dummy still consumes the shot,
    // but the dummy's state must not change.
    {
        Weapon W;
        TrainingDummy D;
        D.Health = 0;
        D.Active = false;
        D.RespawnRemaining = 3.0f;

        bool Attacked = AttackDummy(W, D);

        assert(Attacked);
        assert(W.Ammo == 14);
        assert(D.Health == 0);
        assert(!D.Active);
        assert(D.RespawnRemaining == 3.0f);
    }

    std::cout << "CombatSystem tests passed.\n";
    return 0;
}