#include "Weapon.h"

#include <iostream>

int main()
{
    Weapon W;
    W.Ammo = 10;

    if (!StartReload(W))
    {
        std::cerr << "FAIL: reload did not start\n";
        return 1;
    }

    if (Fire(W))
    {
        std::cerr << "FAIL: weapon fired while reloading\n";
        return 1;
    }

    if (W.Ammo != 10)
    {
        std::cerr << "FAIL: ammo changed while firing was blocked\n";
        return 1;
    }

    std::cout << "PASS: weapon cannot fire while reloading\n";
    return 0;
}