# MM-05 · validation decision · 2026-12-15

**HOLD. Test remains sealed.** The multimodal candidate cleared the TORAI threshold but failed the required positive stress difference versus the same learner using only metrics. The aggregate evidence does not establish a superior multimodal mechanism, a global SOTA win, or readiness for a Q1 submission. No additional tuning, paper or change of endpoint.

[Freeze](https://github.com/buponbonbon/Microservices-RCA/commit/252fec5191ca21a90ac633d40d65589c857baa84) preceded [validation](https://github.com/buponbonbon/Microservices-RCA/actions/runs/49529884680) at da26289. One fixed pass on RE2 validation, 66 incidents from 22 groups. All three repetitions kept together. Dataset lineage shared with development. Original test and all RE3 telemetry unopened. See [protocol](MM_05_PROTOCOL.md), [full aggregates](MM_05_RESULTS.json), [artifact receipts](MM_05_RECEIPTS.json) and [replay](MM_REPLAY_20261215.md).

## Measured outcomes

| Model | Clean hits@1 | Clean hits@3 | Clean MRR | Stress hits@1 | Stress hits@3 | Stress MRR |
|---|---:|---:|---:|---:|---:|---:|
| REV |53/66|58/66|.8586|215/264|233/264|.8636|
| TORAI |47/66|57/66|.7979|192/264|226/264|.8091|
| Multi-source BARO |49/66|62/66|.8405|198/264|248/264|.8443|
| Boosted metrics only |54/66|60/66|.8721|216/264|240/264|.8721|
| Boosted metrics + logs |53/66|58/66|.8582|207/264|236/264|.8498|
| Boosted metrics + traces |53/66|59/66|.8627|211/264|235/264|.8589|
| Same backbone, no margin or lag |53/66|58/66|.8567|212/264|235/264|.8588|
| Margin only |52/66|59/66|.8532|212/264|238/264|.8614|
| Lag only |52/66|57/66|.8492|208/264|232/264|.8498|

Stress is four equally weighted transformations of the same incidents. Validation @1 against TORAI improved by 9.09 percentage points clean (8 gains, 2 losses, stratified group bootstrap 95% interval +1.52 to +19.70) and 8.71 stressed (33 gains, 10 losses, +0.38 to +19.32). Crediting TORAI failures on available inputs still gives +7.58/+8.33. A post hoc exact two-sided sign-flip over the 10 nonzero stress groups gives p=.115 under sign symmetry. Different assumptions and few groups warrant caution. This diagnostic does not change the frozen rule.

Against boosted metrics only, REV had one clean gain and two losses, seven stressed gains and eight losses. Stress delta -0.38 pp (95% interval -5.68 to +4.92). No evidence of a reliable difference in either direction. Against the plain multimodal learner the stress delta was +1.14 pp [0,+3.03], and against metrics + logs +3.03 pp [-0.38,+7.58]. Clean hits tied both. Positive point differences do not imply validated novelty. The paired conditions, repetitions and training seeds are not independent samples.

## Error concentration

| System | Clean REV / metric / TORAI | Stress REV / metric / TORAI | Denominators clean / stress |
|---|---|---|---|
| OB |15 / 15 / 13|62 / 60 / 55|21 / 84|
| SS |21 / 21 / 16|84 / 84 / 68|21 / 84|
| TT |17 / 18 / 18|69 / 72 / 69|24 / 96|

TT accounts for the net shortfall relative to metrics. All eight stress losses against metrics come from two TT auth incidents (delay and socket), each repeated under four transformations. TT train-service loss contributed four wins, TT auth CPU one, and OB product catalog memory two. Across systems, delay localized in only 3/9 clean cases. Removing logs actually raised REV from 53 to 55 hits. SS lacks traces, so its perfect result does not demonstrate three-stream utility. Of the +23 net stressed hits over TORAI, 16 come from SS and 7 from OB. On TT the net gain is zero. Do not tune on these cases or promote a post hoc subset.

## Integrity

The workflow ended in failure status because shard 7 rejected invalid OB checkout CPU repeat 2 timestamps. All 11 ZIP digests, CRCs, source hashes, commits and inventories verified. This is a complete failure-inclusive ledger with 65 usable cases, not a fully successful extraction. All 65 roots present and zero out-of-inventory official ranks. All methods received zero credit for the unsupported record. TORAI also asserted twice on SS carts memory repeat 1 (clean and trace subsampling). No substitutions. 648 of 660 official calls succeeded. One HF index entry (TT auth CPU repeat 1) says logs absent, but processed log series show nonzero changes. Results refer to processed inputs only. Raw validation was not queried.

Validation used 25,467,388 range bytes, 1701 reads and 285 distinct selected members; independent recount checked all 330 incident-condition rows and nine methods. Private ledger SHA256 801f69ddcf6d076926c828bdf931796326bdd2c7bc997f37a99b11919e8c3156. Runtime fields in the JSON are hardware-specific and exclude different pipeline stages. No cross-host speedup inference. See MM_04_PRIOR_ART.md for unsupported recent comparators and the remaining overlap risk. The research decision is terminal for this protocol. The 72 original test cases, including 57 RE2 cases, remain untouched.
