#include "TrainingDummy.h"
#include <iostream>

int main() {
    // Overshoot: 1 second remains, but 2 seconds elapse.
    {
        TrainingDummy D;
        D.Health = 0;
        D.Active = false;
        D.RespawnRemaining = 1.0f;

        UpdateDummy(D, 2.0f);

        if (!D.Active) {
            std::cerr << "FAIL: dummy did not respawn after timer overshoot\n";
            return 1;
        }

        if (D.Health != 100) {
            std::cerr << "FAIL: dummy health was not restored after timer overshoot\n";
            return 1;
        }

        if (D.RespawnRemaining != 0.0f) {
            std::cerr << "FAIL: respawn timer was not reset after timer overshoot\n";
            return 1;
        }
    }

    // Exact boundary: exactly 1 second remains and exactly 1 second elapses.
    {
        TrainingDummy D;
        D.Health = 0;
        D.Active = false;
        D.RespawnRemaining = 1.0f;

        UpdateDummy(D, 1.0f);

        if (!D.Active) {
            std::cerr << "FAIL: dummy did not respawn when timer reached exactly zero\n";
            return 1;
        }

        if (D.Health != 100) {
            std::cerr << "FAIL: dummy health was not restored at exact-zero respawn\n";
            return 1;
        }

        if (D.RespawnRemaining != 0.0f) {
            std::cerr << "FAIL: respawn timer was not reset at exact-zero respawn\n";
            return 1;
        }
    }

    // Negative damage must be ignored completely.
    {
        TrainingDummy D;
        D.Health = 95;
        D.Active = true;
        D.RespawnRemaining = 0.0f;

        DamageDummy(D, -20);

        if (D.Health != 95) {
            std::cerr << "FAIL: negative damage changed dummy health\n";
            return 1;
        }

        if (!D.Active) {
            std::cerr << "FAIL: negative damage changed dummy active state\n";
            return 1;
        }

        if (D.RespawnRemaining != 0.0f) {
            std::cerr << "FAIL: negative damage changed dummy respawn state\n";
            return 1;
        }
    }

    // Zero damage must also be ignored.
    {
        TrainingDummy D;
        D.Health = 95;
        D.Active = true;
        D.RespawnRemaining = 0.0f;

        DamageDummy(D, 0);

        if (D.Health != 95) {
            std::cerr << "FAIL: zero damage changed dummy health\n";
            return 1;
        }

        if (!D.Active || D.RespawnRemaining != 0.0f) {
            std::cerr << "FAIL: zero damage changed dummy state\n";
            return 1;
        }
    }

    std::cout << "PASS: training dummy respawn and damage behavior\n";
    return 0;
}