#include "Player.h"

#include <iostream>

int main()
{
    // Regression: stamina depletion that overshoots below zero must stop sprinting.
    {
        Player P;
        P.Stamina = 5.0f;
        P.IsSprinting = true;

        UpdatePlayer(P, 1.0f);

        if (P.Stamina != 0.0f)
        {
            std::cerr << "FAIL: overshoot depletion did not clamp stamina to zero\n";
            return 1;
        }

        if (P.IsSprinting)
        {
            std::cerr << "FAIL: player remained sprinting after overshoot depletion\n";
            return 1;
        }
    }

    // Boundary regression: landing exactly on zero must also stop sprinting.
    {
        Player P;
        P.Stamina = 20.0f;
        P.IsSprinting = true;

        UpdatePlayer(P, 1.0f);

        if (P.Stamina != 0.0f)
        {
            std::cerr << "FAIL: exact-zero depletion did not leave stamina at zero\n";
            return 1;
        }

        if (P.IsSprinting)
        {
            std::cerr << "FAIL: player remained sprinting when stamina reached exactly zero\n";
            return 1;
        }
    }

    std::cout << "PASS: sprinting stops for overshoot and exact-zero stamina depletion\n";
    return 0;
}
