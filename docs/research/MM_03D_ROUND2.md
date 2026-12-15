# MM-03D · final revision results

Ran 135 fits (nine arms including exact BOOST implementation replay), 2565 seed-ensemble rank entries. No seed rank disagreements. All 285 replay ranks identical. CPU 84.07 s, wall 82.67 s, 361760 KiB peak. Median REV model 306309 serialized bytes, fit total 6.07 s over 15 fits. Private revision.json SHA256 4f79c2bc6541cee973694d743e158377193baf9a1aebfcb823c0e14514a33193 including timing. Twelve tests passed. Model selection budget exhausted.

| AC@1 hits /57 | Clean | Log loss | Trace subsampling | Log delay | Misattributed logs |
|---|---:|---:|---:|---:|---:|
| B_M |52|52|52|52|52|
| B_ML |53|52|53|53|52|
| B_MT |51|51|52|51|51|
| BOOST replay |53|51|53|53|50|
| MARGIN |53|52|53|53|52|
| LAG |53|51|53|53|50|
| REV |54|52|54|54|52|
| AUG |52|52|52|52|52|
| AUG_REV |52|51|52|52|52|

The nine-arm revision is locked. REV has six added features. For each modality, a service's margin over the strongest alternative in the summed peak evidence is differenced against that margin with the modality removed. The other three coordinates measure the forward minus reverse one-bin product of service evidence and the strongest rival's remaining evidence (averaging ties), over adjacent 30 s bins. This is a temporal ranking heuristic. No causal or propagation-path identification. The actual directed trace study is a separate raw increment in round one.

Only one distinct incident (OB product catalog, loss repeat 3) distinguishes REV from B_ML at top one, in clean, trace subsampling and log delay. Check deterministic tree usage before assigning credit to specific inputs. No further search or adjustment. Clean misses are SS payment loss repeat 3, OB currency delay repeat 1 and currency loss repeat 3. Two more OB product catalog loss repeats fail under log loss or misattribution. No concept of 228 independent stressed incidents.
