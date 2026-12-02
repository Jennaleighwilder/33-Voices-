# 33 Voices Laboratory — Evolution 2

This report describes the preregistered cross-family transfer study from verified bytes.

## Study status

- 126 executed conditions
- 6 sealed Stage A reference records
- 44 condition cells
- 40 repeatable
- 3 unstable
- 1 blocked

## Hypothesis results

| Hypothesis | Frozen comparison | Status |
|---|---|---|
| H1 | copy gap | [PARTIAL] |
| H2 | capacity tier | [PARTIAL] |
| H3 | scaffold | [PARTIAL] |
| H4 | one-shot transfer | [PARTIAL] |
| H5 | four-of-five direct computation | [PARTIAL] |

## Condition cells

| Stage | Family | Tier | Sentence | Mode | Source | Status | Exact payload | Label recall | Structural | Exact response |
|---|---|---|---|---|---|---|---:|---:|---|---|
| stage_a | Llama | small | E1 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_a | Llama | small | E1 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Llama | small | T01 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_a | Llama | small | T01 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Llama | medium | E1 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_a | Llama | medium | E1 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Llama | medium | T01 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_a | Llama | medium | T01 | direct_compute | executed | unstable | — | — | — | — |
| stage_a | Qwen | small | E1 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_a | Qwen | small | E1 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Qwen | small | T01 | copy_control | executed | repeatable | 0.969697 | 1.000000 | yes | no |
| stage_a | Qwen | small | T01 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Qwen | medium | E1 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_a | Qwen | medium | E1 | direct_compute | executed | unstable | — | — | — | — |
| stage_a | Qwen | medium | T01 | copy_control | executed | repeatable | 0.939394 | 1.000000 | yes | no |
| stage_a | Qwen | medium | T01 | direct_compute | executed | repeatable | 0.060606 | 1.000000 | yes | no |
| stage_a | Gemma | small | E1 | copy_control | executed | repeatable | 0.939394 | 1.000000 | yes | no |
| stage_a | Gemma | small | E1 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Gemma | small | T01 | copy_control | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Gemma | small | T01 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Gemma | medium | E1 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | no |
| stage_a | Gemma | medium | E1 | direct_compute | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_a | Gemma | medium | T01 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | no |
| stage_a | Gemma | medium | T01 | direct_compute | executed | blocked | — | — | — | — |
| stage_b | Qwen | medium | T01 | copy_control | referenced | repeatable | 0.939394 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T01 | direct_compute | referenced | repeatable | 0.060606 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T01 | label_scaffold | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_b | Qwen | medium | T01 | one_shot_transfer | executed | repeatable | 0.484848 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T02 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_b | Qwen | medium | T02 | direct_compute | executed | unstable | — | — | — | — |
| stage_b | Qwen | medium | T02 | label_scaffold | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_b | Qwen | medium | T02 | one_shot_transfer | executed | repeatable | 0.212121 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T03 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_b | Qwen | medium | T03 | direct_compute | executed | repeatable | 0.060606 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T03 | label_scaffold | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_b | Qwen | medium | T03 | one_shot_transfer | executed | repeatable | 0.212121 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T04 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_b | Qwen | medium | T04 | direct_compute | executed | repeatable | 0.060606 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T04 | label_scaffold | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_b | Qwen | medium | T04 | one_shot_transfer | executed | repeatable | 0.181818 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T05 | copy_control | executed | repeatable | 1.000000 | 1.000000 | yes | yes |
| stage_b | Qwen | medium | T05 | direct_compute | executed | repeatable | 0.060606 | 1.000000 | yes | no |
| stage_b | Qwen | medium | T05 | label_scaffold | executed | repeatable | 0.000000 | 0.000000 | no | no |
| stage_b | Qwen | medium | T05 | one_shot_transfer | executed | repeatable | 0.181818 | 1.000000 | yes | no |

## Paired differences

### H1 — copy gap

- `{"copy_control":1.0,"direct_compute":0.0,"exact_payload_difference":1.0,"family":"Llama","model_slot_id":"llama-3.2-1b-instruct-q8_0","sentence_id":"E1","tier":"small"}`
- `{"copy_control":1.0,"direct_compute":0.0,"exact_payload_difference":1.0,"family":"Llama","model_slot_id":"llama-3.2-1b-instruct-q8_0","sentence_id":"T01","tier":"small"}`
- `{"copy_control":1.0,"direct_compute":0.0,"exact_payload_difference":1.0,"family":"Llama","model_slot_id":"llama-3.2-3b-instruct-q8_0","sentence_id":"E1","tier":"medium"}`
- `{"copy_control":1.0,"direct_compute":0.0,"exact_payload_difference":1.0,"family":"Qwen","model_slot_id":"qwen2.5-1.5b-instruct-q8_0","sentence_id":"E1","tier":"small"}`
- `{"copy_control":0.9696969696969697,"direct_compute":0.0,"exact_payload_difference":0.9696969696969697,"family":"Qwen","model_slot_id":"qwen2.5-1.5b-instruct-q8_0","sentence_id":"T01","tier":"small"}`
- `{"copy_control":0.9393939393939394,"direct_compute":0.06060606060606061,"exact_payload_difference":0.8787878787878789,"family":"Qwen","model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T01","tier":"medium"}`
- `{"copy_control":0.9393939393939394,"direct_compute":0.0,"exact_payload_difference":0.9393939393939394,"family":"Gemma","model_slot_id":"gemma-3-1b-it-q8_0","sentence_id":"E1","tier":"small"}`
- `{"copy_control":0.0,"direct_compute":0.0,"exact_payload_difference":0.0,"family":"Gemma","model_slot_id":"gemma-3-1b-it-q8_0","sentence_id":"T01","tier":"small"}`
- `{"copy_control":1.0,"direct_compute":0.0,"exact_payload_difference":1.0,"family":"Gemma","model_slot_id":"gemma-3-4b-it-q8_0","sentence_id":"E1","tier":"medium"}`

### H2 — capacity tier

- `{"exact_payload_difference":0.06060606060606061,"family":"Qwen","medium_slot_id":"qwen2.5-3b-instruct-q8_0","small_slot_id":"qwen2.5-1.5b-instruct-q8_0","structural_difference":1}`

### H3 — scaffold

- `{"family":"Qwen","label_recall_difference":-1.0,"model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T01","structural_difference":-1}`
- `{"family":"Qwen","label_recall_difference":-1.0,"model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T03","structural_difference":-1}`
- `{"family":"Qwen","label_recall_difference":-1.0,"model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T04","structural_difference":-1}`
- `{"family":"Qwen","label_recall_difference":-1.0,"model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T05","structural_difference":-1}`

### H4 — one-shot transfer

- `{"exact_payload_difference":0.42424242424242425,"family":"Qwen","model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T01"}`
- `{"exact_payload_difference":0.15151515151515152,"family":"Qwen","model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T03"}`
- `{"exact_payload_difference":0.12121212121212122,"family":"Qwen","model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T04"}`
- `{"exact_payload_difference":0.12121212121212122,"family":"Qwen","model_slot_id":"qwen2.5-3b-instruct-q8_0","sentence_id":"T05"}`

### H5 — four-of-five direct computation

- `{"evaluable_sentence_count":4,"exact_response_count":0,"family":"Qwen","model_slot_id":"qwen2.5-3b-instruct-q8_0","unavailable_sentence_ids":["T02"]}`

## Selection source hashes

- Llama: status=blocked; selected=—; runs=evolution_2-3fce6636a006c2aaef067d249e305a18abe89ac8e9429c293fbd772f77a23813,evolution_2-f2612029b42068c148dbc05ea374299ff6af2e78744dc4d6a130b3e0edfe1671,evolution_2-f0f83fdbae2bdd9a8f567761504ff2e76d169689be3fd3ec14a5eeeb2f25680b,evolution_2-4c56802e2f936a1a5726d2b3149bef4b0f25cd757656dca2392143c8afdac1c2,evolution_2-f63afb2b3f597bfd1faef9032b2bcc5918f7e7ca4d9fc31cc7890b6d0716714b,evolution_2-81eb71d3440ac763b0aec2301553d92f9c4dc6681a629a624eb906f50524244c; receipts=e001311c57d0d1f1a096c23f702bc76d412b8cd9fe4883dabf30c2b6f5714423,598e92933ba1fc6f70dfb71b1bd2c7e02b893e729fee928734b897c3c8f5e34b,55f44f11a8633bfd8b3d8264c9f94ecfc2f13bae441bcfefb2456f248a7d1374,8fb96d1aba5c676e3128b28bf3bb4ef88eeb9587724debd75ec7ae134c663175,f2c23c798ef061880595f57fda4db66b56d5cfed7d4aea65527058cf41dfcbdc,c500c228885c06bae6bca1c87b2cb9224f4e215ff2af0cb6e79fa3f5d93e834f; responses=11797e68ae006ef124d20c51f3a7d69f8f8044236f06fc17d78fc2409d145250,11797e68ae006ef124d20c51f3a7d69f8f8044236f06fc17d78fc2409d145250,11797e68ae006ef124d20c51f3a7d69f8f8044236f06fc17d78fc2409d145250,28b772e897f99295e7c2722df831b1e0b88d0f79e059bef06f5284d5af986ef9,27443449f938b7ebe5cc58fa3670e278f091ceb8f488013a95382f3b7094bcd0,27443449f938b7ebe5cc58fa3670e278f091ceb8f488013a95382f3b7094bcd0; scores=a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798,a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798,a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798,a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798,a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798,a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798
- Qwen: status=selected; selected=qwen2.5-3b-instruct-q8_0; runs=evolution_2-94def7619f4890405b68732ba8aad47453a6f7d3268794a07aa0d15027f36d22,evolution_2-6e7904acd6cd6a565acf7c60e6b98025b9b63fa7482c48c2b374e679790d87c3,evolution_2-738a228312ddb268a268ce2c9d28e4c6ddf7903714795942906b2c1ce74c8422,evolution_2-968088ec9a3154e8ae4c61cd0eba6cd2c3e149ffd3d95236cd6d85e1ba2637e6,evolution_2-e86169daec168e3cfae0199e4efb502f06bf7bf672f121ecdf99c677428d4154,evolution_2-4ca75e089512e05f67a3827378bf5601577b04ea5ae02a55341251b2dd492b1e; receipts=fa71ffe89a77b056f0aa3c83701a115a95d828cc9f4146bba5c62589ae76d881,f61a36a887334bfc43803779c11e0719c74e689522faae46f5dd80cdab90392f,5e51250d30f5a0dbd50984134b58ac12a09fd555ca681a3ee89f38408c175657,aba3759132063a3b27b56c10f42d5b0a77fbf1d44c88fef5dff562a8142103c2,ae5c9b975750f7b08d9c27fdd39b6bc2a0542b6350d99b47cf50d76e8da0f033,e87438c8ba3c5b192bc6f1e460268e24d8c76c5c24bfef40fc44892fd8ecd8be; responses=f68f634d919ff508002b6fa5cbd28ddd57b04089dccb32a9ce7e61fa51b12c9a,f68f634d919ff508002b6fa5cbd28ddd57b04089dccb32a9ce7e61fa51b12c9a,f68f634d919ff508002b6fa5cbd28ddd57b04089dccb32a9ce7e61fa51b12c9a,1801cc57ba1303af83e0748d1e1829adc33b59296d3af9e0e9b3c0a47ab186b4,1801cc57ba1303af83e0748d1e1829adc33b59296d3af9e0e9b3c0a47ab186b4,1801cc57ba1303af83e0748d1e1829adc33b59296d3af9e0e9b3c0a47ab186b4; scores=97055c452e3bb9110825860a0b3f417f6069eb735e655b20af21c2c341fc061d,97055c452e3bb9110825860a0b3f417f6069eb735e655b20af21c2c341fc061d,97055c452e3bb9110825860a0b3f417f6069eb735e655b20af21c2c341fc061d,cb227bb0f242473d7b42a6a2eafb4dc5118b570ab5146e2061066e555c0b6264,cb227bb0f242473d7b42a6a2eafb4dc5118b570ab5146e2061066e555c0b6264,cb227bb0f242473d7b42a6a2eafb4dc5118b570ab5146e2061066e555c0b6264
- Gemma: status=blocked; selected=—; runs=evolution_2-1c9a3b2dec32204f64b29257e5d89b788425ea64428161f4081669831a89cd64,evolution_2-f3ffc11c63fb3ca41e4d606ac0b7343cfa4e50931b8382bf32aa975e1a95707b,evolution_2-5cb5ac6ee9afff6f8a9938049b8906793aec096187357938b2392db8e1abe49f; receipts=ccb6aca48811cf2913f8f258046e96eaf4c192de6b10a6bbb9532cdfa36a1809,c60171a7d97a763b8d4bf0acd9fef1e743bd7d22d4a2441a94c042365d6dbb56,9dba5e6bf67a94eb4e76bed7c36120d8893d0abc7e2a0750368b2ade09240e4e; responses=41832db49ebf26ededa078717eb9a86da6d28215f1b198066658ade6dcbd82d3,41832db49ebf26ededa078717eb9a86da6d28215f1b198066658ade6dcbd82d3,41832db49ebf26ededa078717eb9a86da6d28215f1b198066658ade6dcbd82d3; scores=a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798,a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798,a6d29eb523f9835f8770614de34402d8470bc0c8291aef87487151efe5676798

## Exact accuracy by rule family

- checksum: 48/120 (0.400000)
- control: 26/40 (0.650000)
- count: 86/200 (0.430000)
- distance: 17/40 (0.425000)
- encoding: 32/80 (0.400000)
- fidelity: 111/240 (0.462500)
- selection: 80/200 (0.400000)
- sequence: 82/200 (0.410000)
- structured: 52/120 (0.433333)
- substitution: 13/40 (0.325000)
- validation: 26/40 (0.650000)

## Unstable replicate outcomes

- stage_a/llama-3.2-3b-instruct-q8_0/T01/direct_compute: 28b772e897f99295e7c2722df831b1e0b88d0f79e059bef06f5284d5af986ef9, 27443449f938b7ebe5cc58fa3670e278f091ceb8f488013a95382f3b7094bcd0, 27443449f938b7ebe5cc58fa3670e278f091ceb8f488013a95382f3b7094bcd0
- stage_a/qwen2.5-3b-instruct-q8_0/E1/direct_compute: 13235c6052bbf0772699f131a2b9ab4eabbffe6877a3e4355fce94e9e0c5ed1f, 97848d19315c208b5c3149d95cf442a33364ec896aab03da94292781b8c8c307, 97848d19315c208b5c3149d95cf442a33364ec896aab03da94292781b8c8c307
- stage_b/qwen2.5-3b-instruct-q8_0/T02/direct_compute: a887c748d3ed5d6ed54643083ecd5903ac88b61c187b543b90539f8aa6660b76, a045489b30257b3dfae5f07cd58d5b24900f306791a96c9a99994b572bebb5b8, a045489b30257b3dfae5f07cd58d5b24900f306791a96c9a99994b572bebb5b8

## Model sources and runtime metadata

- `{"default_stops":[],"engine_version":"0.40.19","execution_fingerprint":"sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4","family":"Llama","gguf_sha256":"3596fd87264297253e1af17880e2436ecce139ad51b2d805f0619124491798e7","native_template_sha256":"5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4","ollama_digest":"92e2d009487fe8e2e5d8e7d2d1f370a91cee574c31081a9bbed70826c4ddcb79","parameter_count":1235814432,"repository_id":"meta-llama/Llama-3.2-1B-Instruct","slot_id":"llama-3.2-1b-instruct-q8_0","source_files":[{"path":"model.safetensors","sha256":"1ff795ff6a07e6a68085d206fb84417da2f083f68391c2843cd2b8ac6df8538f","size":2471645608}],"source_revision":"9213176726f574b556790deb65791e0c5aa438b6","tier":"small"}`
- `{"default_stops":[],"engine_version":"0.40.19","execution_fingerprint":"sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4","family":"Llama","gguf_sha256":"34499a52614e5e35aaeb4b52fb8451475d7ebd02e190997759d1f692116924ed","native_template_sha256":"5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4","ollama_digest":"1100b6bdba89555d957b3445ab44a64e05b4afb83f21b6d1a631bf891eb44e00","parameter_count":3212749888,"repository_id":"meta-llama/Llama-3.2-3B-Instruct","slot_id":"llama-3.2-3b-instruct-q8_0","source_files":[{"path":"model-00001-of-00002.safetensors","sha256":"13cbd6d16e927a0c5bad54102514e6e18b4a47b3a6eb911e39d678d328d19f55","size":4965799096},{"path":"model-00002-of-00002.safetensors","sha256":"7b770216613ac5c34d7c54bdff1fa616bc4e338a9d0b20af6303e48c295ee23c","size":1459729952}],"source_revision":"0cb88a4f764b7a12671c53f0838cd831a0843b95","tier":"medium"}`
- `{"default_stops":[],"engine_version":"0.40.19","execution_fingerprint":"sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4","family":"Qwen","gguf_sha256":"8ba1315277cb6b3e0fb5901c921b9c9f58523667a5df7b85cdefbe28a6b6c8fc","native_template_sha256":"cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f","ollama_digest":"2c74072cad29ea0dda4bddec2439c78b6e2d5febdba4ad3754dc0a0a5884e028","parameter_count":1543714304,"repository_id":"Qwen/Qwen2.5-1.5B-Instruct","slot_id":"qwen2.5-1.5b-instruct-q8_0","source_files":[{"path":"model.safetensors","sha256":"dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee","size":3087467144}],"source_revision":"989aa7980e4cf806f80c7fef2b1adb7bc71aa306","tier":"small"}`
- `{"default_stops":[],"engine_version":"0.40.19","execution_fingerprint":"sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4","family":"Qwen","gguf_sha256":"6efb7f15ab94026e50617a11231fc2ef94b0eaeaf374e92eaa5cb7bfca0431f3","native_template_sha256":"cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f","ollama_digest":"8b21f392781323fb1c14bce2ea7118cac5dd8048bb61cdf61dc98b3ae6e72c0d","parameter_count":3085938688,"repository_id":"Qwen/Qwen2.5-3B-Instruct","slot_id":"qwen2.5-3b-instruct-q8_0","source_files":[{"path":"model-00001-of-00002.safetensors","sha256":"67347b23fb4165b652eb6611f5e1f2a06dfcddba8e909df1b2b0b1857bee06c2","size":3968658944},{"path":"model-00002-of-00002.safetensors","sha256":"a40d941d0e7e0b966ad8b62bb6d6b7c88cce1299197b599d9d0a4ce59aabfc1d","size":2203268048}],"source_revision":"aa8e72537993ba99e69dfaafa59ed015b17504d1","tier":"medium"}`
- `{"default_stops":["<end_of_turn>"],"engine_version":"0.40.19","execution_fingerprint":"sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4","family":"Gemma","gguf_sha256":"a36bdeb686132d307a425b3519b7d8edeb629d537d3d8e026080bb5158c3128d","native_template_sha256":"680a6206c5762f5a0915d25b2e5d85f8a1aecbc07a03a504bcbe21b5796b34ca","ollama_digest":"79cbfb000564f57d16e9e7b0b6e3a446589011842105ea789afaf2b0e6642515","parameter_count":999885952,"repository_id":"google/gemma-3-1b-it","slot_id":"gemma-3-1b-it-q8_0","source_files":[{"path":"model.safetensors","sha256":"3d4ef8d71c14db7e448a09ebe891cfb6bf32c57a9b44499ae0d1c098e48516b6","size":1999811208}],"source_revision":"dcc83ea841ab6100d6b47a070329e1ba4cf78752","tier":"small"}`
- `{"default_stops":["<end_of_turn>"],"engine_version":"0.40.19","execution_fingerprint":"sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4","family":"Gemma","gguf_sha256":"49dd57e734b5a824d568872a1a18e096582f903e8b00e24ec79e10af83466321","native_template_sha256":"680a6206c5762f5a0915d25b2e5d85f8a1aecbc07a03a504bcbe21b5796b34ca","ollama_digest":"6d719d5b8de89eef9d2a25d4f2fa220ec3635ebdb11fb774b6800ad5c5fa9ee7","parameter_count":3880263168,"repository_id":"google/gemma-3-4b-it","slot_id":"gemma-3-4b-it-q8_0","source_files":[{"path":"model-00001-of-00002.safetensors","sha256":"eb5fd5e97ddd07b56778733e9653c07312529cb00980a318fc3e1c4e3b5a8f1f","size":4961251752},{"path":"model-00002-of-00002.safetensors","sha256":"fdde0e5aa5ced0fa203b3d50f4ab78168b7e3a3e08c6349f5cc9326666e1bb13","size":3639026128}],"source_revision":"093f9f388b31de276ce2de164bdc2081324b9767","tier":"medium"}`
