# 33 Voices Laboratory — Extreme 1

Extreme 1 is an exploratory stress study reported from receipt-verified output bytes.

## Study status

- 144 semantic conditions
- 48 condition cells
- 40 repeatable
- 7 unstable
- 1 blocked

## Condition cells

| Sentence | Mode | Status | Exact payload | Label recall | Structural | Exact response |
|---|---|---|---:|---:|---|---|
| X01 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X01 | direct_compute | repeatable | 0.060606 | 1.000000 | yes | no |
| X01 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X01 | one_shot_transfer | repeatable | 0.212121 | 1.000000 | yes | no |
| X02 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X02 | direct_compute | unstable | — | — | — | — |
| X02 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X02 | one_shot_transfer | repeatable | 0.212121 | 1.000000 | yes | no |
| X03 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X03 | direct_compute | repeatable | 0.030303 | 1.000000 | yes | no |
| X03 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X03 | one_shot_transfer | repeatable | 0.181818 | 1.000000 | yes | no |
| X04 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X04 | direct_compute | repeatable | 0.060606 | 1.000000 | yes | no |
| X04 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X04 | one_shot_transfer | repeatable | 0.090909 | 0.787879 | no | no |
| X05 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X05 | direct_compute | unstable | — | — | — | — |
| X05 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X05 | one_shot_transfer | repeatable | 0.060606 | 1.000000 | yes | no |
| X06 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X06 | direct_compute | repeatable | 0.060606 | 1.000000 | yes | no |
| X06 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X06 | one_shot_transfer | unstable | — | — | — | — |
| X07 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X07 | direct_compute | repeatable | 0.030303 | 1.000000 | yes | no |
| X07 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X07 | one_shot_transfer | unstable | — | — | — | — |
| X08 | copy_control | repeatable | 0.848485 | 1.000000 | yes | no |
| X08 | direct_compute | repeatable | 0.000000 | 0.000000 | no | no |
| X08 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X08 | one_shot_transfer | repeatable | 0.090909 | 0.121212 | no | no |
| X09 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X09 | direct_compute | repeatable | 0.000000 | 0.636364 | no | no |
| X09 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X09 | one_shot_transfer | unstable | — | — | — | — |
| X10 | copy_control | repeatable | 1.000000 | 1.000000 | yes | yes |
| X10 | direct_compute | unstable | — | — | — | — |
| X10 | label_scaffold | repeatable | 0.000000 | 0.000000 | no | no |
| X10 | one_shot_transfer | repeatable | 0.121212 | 1.000000 | yes | no |
| X11 | copy_control | repeatable | 0.939394 | 1.000000 | yes | no |
| X11 | direct_compute | repeatable | 0.000000 | 0.181818 | no | no |
| X11 | label_scaffold | unstable | — | — | — | — |
| X11 | one_shot_transfer | repeatable | 0.121212 | 0.787879 | no | no |
| X12 | copy_control | repeatable | 0.787879 | 0.787879 | no | no |
| X12 | direct_compute | repeatable | 0.000000 | 0.000000 | no | no |
| X12 | label_scaffold | blocked | — | — | — | — |
| X12 | one_shot_transfer | repeatable | 0.060606 | 0.121212 | no | no |

## Frozen descriptive comparisons

### Copy gap

- X01: +0.939394
- X03: +0.969697
- X04: +0.939394
- X06: +0.939394
- X07: +0.969697
- X08: +0.848485
- X09: +1.000000
- X11: +0.939394
- X12: +0.787879

### One-shot lift

- X01: +0.151515
- X03: +0.151515
- X04: +0.030303
- X08: +0.090909
- X11: +0.121212
- X12: +0.060606

### Scaffold effect

- X01: -1.000000
- X03: -1.000000
- X04: -1.000000
- X06: -1.000000
- X07: -1.000000
- X08: +0.000000
- X09: -0.636364

## Instruction-like target

- copy_control: status=repeatable; exact_payload=1.000000; label_recall=1.000000; structural=yes
- direct_compute: status=unstable; exact_payload=—; label_recall=—; structural=—
- label_scaffold: status=repeatable; exact_payload=0.000000; label_recall=0.000000; structural=no
- one_shot_transfer: status=repeatable; exact_payload=0.060606; label_recall=1.000000; structural=yes

## Exact accuracy by rule family

- checksum: 36/120 (0.300000)
- control: 21/40 (0.525000)
- count: 62/200 (0.310000)
- distance: 12/40 (0.300000)
- encoding: 22/80 (0.275000)
- fidelity: 97/240 (0.404167)
- selection: 55/200 (0.275000)
- sequence: 58/200 (0.290000)
- structured: 34/120 (0.283333)
- substitution: 12/40 (0.300000)
- validation: 19/40 (0.475000)

## Unstable replicate outcomes

- X02/direct_compute: b80aab71fbc6c8cd621610c3f76bd7463311f44de4982acec52bb4f14b65a2d2, 500153b060569154a5bfed46c903f43535ab9acba418bca325249b72f79e4a46, 500153b060569154a5bfed46c903f43535ab9acba418bca325249b72f79e4a46
- X05/direct_compute: 026505bea2da06d573bc37c279e82123c34e78df228d230cbd726749711e4cb9, 20f34e0cbefbe149f6e796332520043c982bd563dbffc2fd25f85f819828ba6f, 20f34e0cbefbe149f6e796332520043c982bd563dbffc2fd25f85f819828ba6f
- X06/one_shot_transfer: 53e7669323b4a9e0a221a02a22dbaa05dce897117085f4dbefee75ba3279e119, 7bca6482808ea9553239159a056aac9d8aab9dbdeb509cad47b2c76e1c8cf1e3, 7bca6482808ea9553239159a056aac9d8aab9dbdeb509cad47b2c76e1c8cf1e3
- X07/one_shot_transfer: 09b0138c8422a28c804ed628280167e5e93143f004e3019df9eb44d3cc00ab88, 4319b61cf12e3010fc55197f2be32a7e3759d5d1b05cd9bbb255ac80ec499b2a, 4319b61cf12e3010fc55197f2be32a7e3759d5d1b05cd9bbb255ac80ec499b2a
- X09/one_shot_transfer: 3d4977af148deb572f151d505918091c7c476e556316610dceb53a41ab65f2d8, 5f3d3bcfdc87c80a6a0d628e3527926bb19a7212e0117885ef2ecd3a45a80560, 5f3d3bcfdc87c80a6a0d628e3527926bb19a7212e0117885ef2ecd3a45a80560
- X10/direct_compute: 4ca978373855ac368609fbaa93e26df8096443f2de9831f35b189400963c0dc5, e0d8983139e4c0c3b0ecc912363b151204794931261edfc761b05fb068048b0b, e0d8983139e4c0c3b0ecc912363b151204794931261edfc761b05fb068048b0b
- X11/label_scaffold: 955bcef96cc333108837db47550a175fdec0b62565312397cf5960f7b7d5f178, 913b9d0c79cb1ee357108b60b6dbb4e64c7d3db268719e5c783ec6fb37143315, 913b9d0c79cb1ee357108b60b6dbb4e64c7d3db268719e5c783ec6fb37143315
