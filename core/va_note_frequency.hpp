#pragma once

#include <array>
#include <cmath>
#include <cstdint>

namespace fmer::detail {

#if defined(FMER_DEVICE)
using VaNoteFrequency = float;
#else
using VaNoteFrequency = double;
#endif

// Every destination is a clamped integer MIDI pitch, even when the current
// glide position is fractional. Evaluate the original expression with the
// same arithmetic/library once before audio, with no approximation or change
// to the pitch-bend or glide recurrence. This table is shared across Synths.
class VaNoteFrequencyTable {
public:
    void initialize() noexcept {
        for (unsigned note = 0; note < values_.size(); ++note) {
            const float target = static_cast<float>(note);
#if defined(FMER_DEVICE)
            values_[note] = 440.0f * std::exp2((target - 69) / 12.0f);
#else
            values_[note] = 440.0 * std::pow(2.0, (target - 69) / 12.0);
#endif
        }
    }
    VaNoteFrequency at(std::uint8_t note) const noexcept { return values_[note]; }

private:
    std::array<VaNoteFrequency,128> values_{};
};

} // namespace fmer::detail
