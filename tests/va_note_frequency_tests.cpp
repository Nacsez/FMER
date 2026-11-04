#include "va_note_frequency.hpp"
#include <cmath>
#include <cstdio>
#include <cstring>

int main() {
    fmer::detail::VaNoteFrequencyTable table;
    table.initialize();
    fmer::detail::VaNoteFrequency first[128]{};
    for (unsigned note = 0; note < 128; ++note) {
        // Volatile input keeps the reference a runtime library calculation;
        // it must not become a compiler-folded approximation to the target.
        volatile float source = static_cast<float>(note);
        const float target = source;
#if defined(FMER_DEVICE)
        const float expected = 440.0f * std::exp2((target - 69) / 12.0f);
#else
        const double expected = 440.0 * std::pow(2.0, (target - 69) / 12.0);
#endif
        const auto actual = table.at(static_cast<std::uint8_t>(note));
        if (std::memcmp(&expected, &actual, sizeof actual)) {
            std::fprintf(stderr, "VA destination frequency differs at note %u\n", note);
            return 1;
        }
        first[note] = actual;
    }
    table.initialize();
    for (unsigned note = 0; note < 128; ++note) {
        const auto actual = table.at(static_cast<std::uint8_t>(note));
        if (std::memcmp(&first[note], &actual, sizeof actual)) return 2;
    }
    static_assert(sizeof table == 128 * sizeof(fmer::detail::VaNoteFrequency),
                  "Pitch table must have no hidden mutable bookkeeping");
    std::puts("All128 destination frequencies and repeat initialization are bit-exact");
    return 0;
}
