# Protocol

Written on 2 January 2027, before anything was measured with the code in this repository. It fixes what is measured, how, and what counts as success or failure. Later changes are only appended to the [change log](#11-change-log); the text above it is never rewritten.

## 1. Background and what was already known

A network with fixed weights computes each matrix-vector product with a circuit of adders and shifts. A compiler, here [Alkaid](https://github.com/calad0i/alkaid) 0.8.2, builds that circuit with a fast greedy heuristic. Some networks apply the same matrix to every particle or position, so one smaller circuit is reused many times. adderforge runs a long search on such a matrix: it starts from a compiler circuit, removes a few adders, rebuilds the missing part another way, and keeps the result if it is not worse. Cost is counted in LUTs, the basic logic cells of an FPGA.

This protocol was not written from a blank slate:

- A private prototype, whose code is not in this repository, ran an earlier version of the search on all ten permutation-invariant [JEDI-linear](https://github.com/calad0i/JEDI-linear) networks. The 5 % threshold, the choice of the two 128-particle networks and the definition of "heavily repeated" (section 3) were all made **after** seeing its results. On JEDI-linear this protocol is therefore a **confirmation with new code**, not a blind prediction.
- The prototype also looked at two published [jet-transformer](https://github.com/Aaddy-1/hgq-jetformer) networks, where the search gained little. Only then did the muon network become the second family. The transformer is reported as a secondary family whatever it shows, and carries no hypothesis.
- Two things are blind: the muon-tracking network, which is not trained yet, and the dense test matrices, which are not generated yet.
- No circuit found by the prototype enters this repository or is used as a starting point.

## 2. Hypotheses

- **H1a and H1b.** On the heavily repeated matrices of the permutation-invariant JEDI-linear network with 128 particles and 3 features (H1a) or 16 features (H1b), the search saves at least 5 % of the LUTs against the best of 30 Alkaid configurations, and uses fewer LUTs than random restarts of Alkaid given the same CPU time, with identical output and a latency at most 2 % above that of Alkaid's own circuit for the same matrix (the faster of two, defined in section 5). "H1 holds" is said only if both hold. If one holds, that network is named and the other is stated as failed.
- **H2.** The same is true, with a threshold of 2 %, on a second family: a muon-tracking network, a convolution trained on the public [fake-TGC](https://huggingface.co/datasets/Calad/fake-TGC) dataset. H2 tests that the effect exists in another family, not that it has the same size. Below 2 % the search is not worth its cost.
- **H3.** A search heuristic proposed by a language model beats ours on unseen dense matrices (section 9).

H1 and H2 are decided with the search frozen at the tag `search-v1` (section 6). If the H3 experiment finds a better heuristic, its results on these networks are published separately and do not change those verdicts.

## 3. Primary metric

- **Group.** The copies of a matrix form one group if they have the same weights and the same input ranges, so that one circuit serves them all. A group is **heavily repeated** if it is applied to at least half of the particles, or positions, that its layer processes. This definition was chosen after the prototype and favours us compared with "2 copies or more".
- **LUTs of a circuit.** The circuit is written to Verilog and synthesised alone with Yosys; the count is the number of LUT cells. The Verilog generator, the Yosys version and the script are the same for every method, and are frozen with the judge (tag `judge-v1`) before the search is measured.
- **LUTs of a network, for one method.** The sum, over its heavily repeated groups, of the LUTs of one copy × the number of copies. Every such group counts, improved or not.
- **Saving.** 1 − LUTs(search) / LUTs(best-of-30), per network. It is compared with the threshold without rounding.
- **Always in the same table,** next to the primary saving: the saving over all groups with 2 copies or more, and the saving over the whole network (LUTs saved, divided by the LUTs of all its logic). Nothing is estimated from a sample.
- **Identical output.** A circuit counts only if the judge, which shares no code with the search, follows its integer coefficients adder by adder, obtains exactly the matrix, and finds every signal wide enough for its range. A circuit that fails is discarded and reported.

## 4. Comparisons and budgets

**Same inputs for every method.** Alkaid's solver takes the range of each input (`qintervals`) and its arrival time (`latencies`) as arguments. If `qintervals` is not passed, Alkaid 0.8.2 assumes that every input lies in [−128, 127] with step 1, whatever the network needs, and that would handicap the rival. So the 30 configurations, the restarts, the default circuit of section 5 and our search all receive the real input ranges of the group, and input latencies of 0. In the restarts, the ranges are permuted together with the inputs.

**Best-of-30.** Alkaid's `cmvm_solve` with `method0` in {`wmc`, `wmc-dc`, `wmc-pdc`, `mc`, `mc-dc`, `mc-pdc`} × `hard_dc` in {−1, 0, 1, 2, 3}. Apart from the inputs above, every other option keeps its default; (`wmc`, −1) is Alkaid's default. All 30 circuits of a group go to Yosys. The rival is the one with the fewest LUTs **for that group**, not one configuration for the whole network, among those within the latency limit (section 5). It is a single number, the rival's best, while the search is judged seed by seed.

**One-bit inputs.** When Alkaid compiles a network, its tracer does not always send the whole matrix to `cmvm_solve`: with its default options it first moves inputs that are 1 bit wide into lookup tables, six at a time, and only the rest becomes adders. Calling `cmvm_solve` directly misses that. A group is in this case if the tracer, run with its default options on the group's matrix and real input ranges, returns a circuit with at least one lookup table; in Alkaid 0.8.2 that happens when some output has non-zero weights on 6 or more one-bit inputs. For such a group the rival also includes the full circuit that the tracer generates, as a 31st candidate measured in the same way. The judge checks that it computes the same matrix, going through every entry of its tables. The number of groups in this case is published for every network.

**Restarts.** Alkaid is run repeatedly on the same matrix with its inputs and outputs randomly permuted, taking the 30 configurations in turn, until it has used the CPU time of our slowest seed on that group (same machine, one thread; the number of restarts is recorded so that the run can be repeated). Among its circuits within the latency limit, the 30 distinct ones that are cheapest by Alkaid's own cost estimate go to Yosys, and the one with the fewest LUTs is kept. If none beats the best-of-30 circuit, that circuit is kept. There is one restart run per seed.

**Search.** It may start from any of the 30 configuration circuits. For each group and seed it gets B work units and may send at most 30 circuits to Yosys. It returns the one with the fewest LUTs within the latency limit. If none is valid and better, it returns the best-of-30 circuit and saves 0 on that group.

**Budget B.** A work unit is a count of search steps that does not depend on the machine; it is defined with the search. B is one value for every group, network and family. It is fixed when the search is frozen, with train and validation networks only: the smallest power of two after which doubling it improves the median validation saving by less than 0.5 percentage points, and never more than what takes 10 CPU-minutes per group on one thread of the reference machine. It is not tuned again for the second family.

## 5. Latency

The latency of a circuit is the latest arrival time at any of its outputs under Alkaid's delay model, with all inputs arriving at time 0, recomputed by the judge. The parameters of the model are the ones Alkaid uses when it compiles a network (the defaults of its tracer: adder size 1, carry size 1), not the ones `cmvm_solve` reports (−1, −1). They are frozen with `judge-v1`.

For each group, the limit is 1.02 × the lower of two latencies: that of the circuit Alkaid builds with its default options, and that of the circuit it builds with `hard_dc=2`, the option that the authors of JEDI-linear used. Both get the inputs of section 4 and both are among the 30 configurations, so at least one rival circuit is always within the limit. The limit applies equally to our circuits, to the 30 configurations and to the restarts: a circuit above it does not count, for anyone. Adder depth is published as well.

Hardware latency is a whole number of clock cycles, so this model can pass where the hardware gains a cycle, or the reverse. Section 8 covers that.

## 6. Data, freezing and opening

| Family | Train | Validation | Test |
|---|---|---|---|
| JEDI-linear, permutation-invariant: 5 sizes × 3 or 16 features, one published model each | 8, 16 and 32 particles (6 networks) | 64 particles (2 networks) | 128 particles (2 networks): confirmation, not blind |
| Muon tracking | none | none | the whole network, blind |
| Dense matrices generated from a known circuit | generated | generated | 40 matrices, generated at opening, blind |
| Jet transformer | none | none | secondary, already seen |

- **Split by network.** All the matrices of a network are in the same part.
- **What may be looked at.** Train: everything. Validation: only to fix B, to compare variants of the search and to select heuristics; the language model gets no feedback from it. Test: before opening, matrices may be extracted and hashed, but nothing is compiled, searched or synthesised on them, by any method.
- **Freeze.** The search is frozen at the tag `search-v1`, and the value of B is appended to the change log in that commit. Development never touches a test network.
- **Seeds.** Exactly 10 per run. Seed *i* (0 to 9) is the first 8 bytes of the SHA-256 of `<hash of the frozen commit>:<i>`, so no seed can have been used during development. No seed is added or dropped afterwards.
- **Opening.** Each test is opened once, after the freeze. The final run covers all ten JEDI-linear networks with the same code, B and seeds, and all ten are published in one table whatever they show.
- **Muon network.** Its recipe (architecture, quantisation, including whether all positions share it, training settings, and an acceptance criterion based on accuracy only) is appended to the change log before training, without looking at any saving. The first network that meets the criterion is the network. The search is not run on it before it is accepted and the search is frozen. Every network that ever goes through the search is reported.
- **Reruns.** If a bug invalidates an opened run, it is rerun only after a change-log entry that describes the bug, and both results are published.

## 7. Decision rules

For each network and seed there are two results: the saving against best-of-30, and whether the search uses strictly fewer LUTs than the restart run of the same seed.

- **H1a, H1b (each network on its own).** At most 1 of the 10 seeds has a saving below 5.0 %, **and** at most 1 of the 10 seeds fails to beat its restart run.
- **H2.** The same two conditions, with 2.0 %.
- **Why 9 of 10 and not the median.** If the true median saving were exactly at the threshold, the sample median would pass half of the time; 9 of 10 seeds pass about 1 % of the time.
- **Published for every network:** the 10 values, with their median, minimum and maximum. The best seed is never reported alone.

## 8. Vivado

Yosys decides the verdicts. Vivado, the vendor's tool, confirms them and does not replace them. For each heavily repeated group, Vivado synthesises the circuit of the median seed (the seed with the 5th lowest saving of the 10) and, at least, the best-of-30 circuit and Alkaid's default circuit; the rival's count is the lowest of these. The options, the device and the list of circuits are appended to the change log before the first comparative synthesis. Vivado's timing is reported next to the latency of section 5.

Each of H1a, H1b and H2 then gets one of three verdicts:

- **met and confirmed:** the same threshold is reached in Vivado;
- **met, not confirmed:** Vivado disagrees or was not run. The reason and both figures go in the same sentence, wherever the result is quoted;
- **not met.**

## 9. H3: a heuristic proposed by a language model

- **What changes.** One function of the search: the one that chooses which adders to remove and in which order to try the rebuilds. The language model cannot see or change the judge, the score, the budgets or the test.
- **Score.** On dense matrices generated from a known circuit, the gap is (adders found − adders of the known circuit) / adders of the known circuit, with a fixed work budget. It is the median of 10 seeds for each matrix, averaged over the matrices; lower is better. The work budget is fixed with train matrices before any heuristic is proposed.
- **Four arms, same budget.** (1) [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve). (2) Independent proposals with no history, keeping the best. (3) A sequential loop that always improves the best so far and undoes what gets worse. (4) Tuning the parameters of our heuristic, with no language model. Every run scores the same number of candidates, arms 1 to 3 use the same models and settings, and each arm is run three times. That number is fixed after a pilot, before the experiment. Improvement is plotted against candidates scored and against dollars spent.
- **Freeze.** Before the test exists, one commit (tag `heuristics-v1`) names three heuristics: the one with the best validation score among arms 1 to 3, the one with the best validation score in arm 4, and ours, which is the one in `search-v1`.
- **Test.** 40 dense matrices, generated after that tag with the generator settings of validation and a seed derived from the hash of the tagged commit. It is opened once.
- **H3 holds if all three are true.** (a) On the test, the chosen heuristic has a lower mean gap than ours and than the best of arm 4. (b) For each of these two comparisons, the 95 % paired bootstrap interval of the mean difference, resampling the 40 matrices, excludes zero. (c) Its total CPU time on the test is at most 1.5 × that of ours with the same work budget.
- The best heuristic of every run is also scored on the test and published. That does not change the verdict.

## 10. What refutes each hypothesis, and what is published then

- **H1a or H1b is refuted** if either seed condition of section 7 fails on its network.
- **H2 is refuted** if either condition fails on the muon network, or if the accepted network has no heavily repeated group.
- **H3 is refuted** if any of its three conditions fails. If a simpler arm wins, that is reported in the same way as a win for OpenEvolve.

| Result | What is said |
|---|---|
| H1a, H1b and H2 hold | The search saves LUTs on repeated matrices in two families of networks. |
| H1a and H1b hold, H2 fails or is not tested | The work is presented as a measurement: how much margin the compiler leaves, and where. No general claim. |
| Only one of H1a and H1b holds | That network is named and the other is stated as failed. Presented as a measurement, whatever H2 shows. |
| Neither holds | "H1 is not met", with the measured savings. |

- The same tables are published in every case: all ten JEDI-linear networks, the muon network, the transformer, and the four arms of H3.
- An experiment that was not run is reported as "not tested", never as met.
- If a later check of a whole network (simulation on real data, formal equivalence) finds any difference in the output, the verdict is withdrawn until the bug is fixed under the rerun rule of section 6.

## 11. Change log

Every change to this protocol, and every value that the sections above leave to be fixed later, is appended here with its date and its reason. Earlier text is not edited.

- 2027-01-02: first version.
