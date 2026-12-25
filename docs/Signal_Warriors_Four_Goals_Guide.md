# Four Goals, Four Cards

**How to understand and show the live demo on the Quantum experiments page**

- **Version:** 1.0
- **Date:** 25 December 2026
- **Project:** Signal Warriors
- **For:** the team, judges and everyone who is new to the topic

> You need no maths and no quantum knowledge. Each card is explained with an everyday picture, a real example and a one-minute test.

**How to use this guide.** Read chapter 1 first. Then open the dashboard at `http://127.0.0.1:5173/#/experiments` and read the chapter of a card while you click it.

<a id="sec-idea"></a>

# 1 The idea behind all four cards

<a id="sec-same"></a>

## 1.1 All four cards ask the same kind of question

Every card has a list of **yes-or-no decisions**. Which ones should be “yes”?

- Each decision is one **switch**: 1 means yes, 0 means no.
- One decision is one **qubit**. A qubit is the smallest part of a quantum computer.
- A list of switches such as `110100000` is a **plan**.
- Every plan gets a **score**. A higher score is better.
- With 9 decisions there are 512 plans. With 12 there are 4,096.

**Why is this hard?** Decisions change each other. Two good repairs can do the same job twice. Two cells can disturb each other. So you cannot simply switch on everything that looks good.

<a id="fig-goal-cards"></a>

![Figure 1. The four cards at the top of the page](manual-images/goal-cards.jpg)

Click a card. The live demo below it opens with the clearest real example for that goal.

<a id="sec-parts"></a>

## 1.2 The parts of the live demo

<a id="fig-goal-parts"></a>

![Figure 2. The live demo, here for KPI optimisation](manual-images/goal-parts.jpg)

1. **Story.** Six short steps. **Play story** changes the step every 7 seconds and moves the picture with the words.
2. **Picture.** What the plan does in the network. It changes with every click.
3. **Score.** Your plan compared with the best one. The bar is green when you have the best plan.
4. **Results.** The most important numbers of your plan.
5. **Edit.** Change one real condition. Everything is calculated again at once.
6. **Show a plan.** Compare no change, the exact best plan, the AI, the simulator and the real IBM chip.
7. **Switches.** The decisions. Click one to turn it on or off.

At the top right you can choose another workbook sheet, and 9 or 12 decisions.

<a id="sec-edit"></a>

## 1.3 What happens when you edit

- The best plan is found again in the browser, by checking every plan. This takes a moment, not minutes.
- If **Always show the new best plan** is on, the picture jumps to the new best plan. Turn it off to see how your old plan does under the new condition.
- The buttons for AI, Aer and IBM disappear, because those plans were made for the recorded value. **Recorded value** brings them back.
- Nothing is changed on a real network.

<a id="sec-kpi"></a>

# 2 KPI optimisation

> **The question:** Which repairs should the engineers make?

**Everyday picture.** Three machines are broken and the team is small. Some repairs fix two problems at once. Some do the same job twice. Some do not fit together.

<a id="sec-kpi-see"></a>

## 2.1 What you see

The example uses the three worst 15-minute windows of the Tokyo sheet. Together they have 10 bad KPIs, for example latency, jitter and video quality. A **KPI** is a number that shows how well the network works. Each red bar is a bad KPI. It turns green when the chosen repairs help it enough.

- **One switch:** make one repair in one window, for example “Reroute backhaul traffic” in window 163.
- **Score:** help for the bad KPIs, minus the work, the overlap and the clashes.

<a id="fig-goal-kpi-before"></a>

![Figure 3. KPI optimisation before: no repair, 10 bad KPIs](manual-images/goal-kpi-before.jpg)

<a id="fig-goal-kpi-after"></a>

![Figure 4. KPI optimisation after: the best plan repairs 9 of 10](manual-images/goal-kpi-after.jpg)

<a id="sec-kpi-plans"></a>

## 2.2 Compare the plans

<a id="tab-1"></a>
**Table 1. KPI plans for Tokyo, 9 decisions**

| Plan | Switches | Score | Bad KPIs repaired | Work needed |
|---|---|---|---|---|
| Change nothing | `000000000` | 0 | 0 of 10 | 0 |
| One repair alone | `000100000` | 9.48 | 2 of 10 | 0.8 |
| Everything on | `111111111` | 24.51 | 9 of 10 | 17.1 |
| **Exact best** | `111110101` | **30.76** | **9 of 10** | **10.1** |
| AI plan | `110010000` | 17.09 | 5 of 10 | 3.8 |
| Aer (simulator) | `111110101` | 30.76 | 9 of 10 | 10.1 |
| IBM (real chip) | `111110101` | 30.76 | 9 of 10 | 10.1 |

**What to learn:** turning on everything repairs no more KPIs than the best plan, but needs much more work, and two of the repairs do not fit together. Good planning means leaving things out.

<a id="sec-kpi-edit"></a>

## 2.3 Edit: how bad are the KPIs?

<a id="tab-2"></a>
**Table 2. The best plan when the problem gets smaller or bigger**

| Problem size | Best plan | Repairs | Bad KPIs repaired | Best score |
|---|---|---|---|---|
| 20% | `100100000` | 2 | 4 of 10 | 1.69 |
| 40% | `101100100` | 4 | 7 of 10 | 6.79 |
| 60% | `101110100` | 5 | 8 of 10 | 13.87 |
| **100% (recorded)** | `111110101` | 7 | 9 of 10 | 30.76 |
| 160% | `111110101` | 7 | 9 of 10 | 46.57 |

**What to learn:** a small problem is not worth many repairs. When the problem grows, more repairs pay off.

<a id="fig-goal-kpi-edit"></a>

![Figure 5. KPI optimisation at 40% of the problem: only 4 repairs are worth the work](manual-images/goal-kpi-edit.jpg)

<a id="sec-kpi-try"></a>

## 2.4 Try it in one minute

1. Click the card **KPI optimisation**.
2. Press **Change nothing**. All bars are red.
3. Turn on “Apply QoS traffic shaping · Tokyo window 58”. The score becomes 9.48 and two bars turn green.
4. Turn on all nine switches. The score is 24.51, and a warning says that two repairs must not run together.
5. Press **Exact best**. The score is 30.76 with only seven repairs.
6. Move the slider to 40%. The best plan now has only four repairs.

**Say this to a judge:** “The quantum computer does not predict the problem. It chooses the best set of repairs, and it knows that repairs overlap and cost work.”

**Be honest about:** the forecast is a normal method, not a quantum method. The strength of each repair is an assumption of the project.

<a id="sec-routing"></a>

# 3 Traffic routing

> **The question:** Which traffic should take another road?

**Everyday picture.** One road is full of cars. If some cars take a second road, everyone gets home faster. If too many do, the second road is full or the way is too long.

<a id="sec-routing-see"></a>

## 3.1 What you see

The example uses all eight locations. Each line is a cable between cities. **Core** is the centre of the network, in Singapore. The number on a cable says how full it is; above 100% there is more traffic than the cable can carry. Point at a switch, and both paths of that traffic get a blue border: a solid border for the main path and a dashed one for the second path.

- **One switch:** move one group of traffic, for example “Berlin · AT&T · n260 · 5G NSA”, to its second path.
- **Score:** less delay for all traffic. The number is negative, so **closer to 0 is better**.

<a id="fig-goal-routing-before"></a>

![Figure 6. Traffic routing before: every group uses its main path](manual-images/goal-routing-before.jpg)

<a id="fig-goal-routing-after"></a>

![Figure 7. Traffic routing after: 8 of 9 groups use their second path](manual-images/goal-routing-after.jpg)

<a id="sec-routing-plans"></a>

## 3.2 Compare the plans

<a id="tab-3"></a>
**Table 3. Routing plans for all locations, 9 decisions**

| Plan | Switches | Score | Average delay | Busiest link |
|---|---|---|---|---|
| Change nothing | `000000000` | -85.18 | 527.1 ms | 181% full |
| One group alone | `010000000` | -84.42 | 502.6 ms | 179% full |
| Everything on | `111111111` | -83.17 | 426.0 ms | 163% full |
| **Exact best** | `111111101` | **-82.52** | **425.3 ms** | **163% full** |
| AI plan | `111111101` | -82.52 | 425.3 ms | 163% full |
| Aer (simulator) | `111111101` | -82.52 | 425.3 ms | 163% full |
| IBM (real chip) | `111111101` | -82.52 | 425.3 ms | 163% full |

**What to learn:** better routing cuts the average delay by about 100 ms, but some cables stay too full. Clever routing cannot replace missing capacity.

<a id="sec-routing-edit"></a>

## 3.3 Edit: how wide is the busiest cable?

<a id="tab-4"></a>
**Table 4. The best plan when the cable Core – Mumbai gets wider**

| Capacity | Best plan | Groups moved | Average delay | Links above 90% |
|---|---|---|---|---|
| 1,000 Mbps | `111111101` | 8 | 647.0 ms | 4 |
| **1,500 Mbps (recorded)** | `111111101` | 8 | 425.3 ms | 4 |
| 3,500 Mbps | `011111101` | 7 | 228.7 ms | 3 |
| 4,000 Mbps | `011011101` | 6 | 228.2 ms | 3 |
| 5,000 Mbps | `011000101` | 4 | 227.7 ms | 3 |

**What to learn:** when the main road is wide enough, fewer cars need the long way round. After about 3,000 Mbps, more capacity here hardly helps, because now another cable, Kolkata to Core, is the problem.

<a id="fig-goal-routing-edit"></a>

![Figure 8. Traffic routing with a cable of 4,000 Mbps: only 6 groups need to move](manual-images/goal-routing-edit.jpg)

<a id="sec-routing-try"></a>

## 3.4 Try it in one minute

1. Click the card **Traffic routing**.
2. Press **Change nothing**. The cable from Mumbai to Core is 181% full.
3. Point at a switch and look for the blue borders. They show both paths.
4. Press **Exact best**. The average delay falls from 527.1 to 425.3 ms.
5. Move the slider to 4,000 Mbps. The cable gets thinner and greener, and only 6 groups are moved.

**Say this to a judge:** “We do not just move traffic away from the full cable. We check what that does to all the other cables too.”

**Be honest about:** the cables and their sizes are assumed, because the Excel files do not contain them. The distances between the cities are real. Traffic is set to a busy level, 1.6 times the normal value.

<a id="sec-placement"></a>

# 4 Tower placement

> **The question:** Where should the emergency cells go?

**Everyday picture.** A flood has destroyed the main tower. You have only two mobile towers on trucks. Where do you park them so that most people can call for help?

<a id="sec-placement-see"></a>

## 4.1 What you see

The map shows a city area of 12 by 12 km for Tokyo. Each dot is a place with people; a bigger dot means more people. Red dots have no signal, green dots have signal. The numbers 1 to 9 are possible places. The big circle shows how far a cell reaches. The red cross is the failed tower.

- **One switch:** put an emergency cell at one numbered place.
- **Score:** the share of people with signal, minus a strong penalty if the number of cells is wrong.

<a id="fig-goal-placement-before"></a>

![Figure 9. Tower placement before: the main tower has failed, nobody has signal](manual-images/goal-placement-before.jpg)

<a id="fig-goal-placement-after"></a>

![Figure 10. Tower placement after: two cells bring the signal back](manual-images/goal-placement-after.jpg)

<a id="sec-placement-plans"></a>

## 4.2 Compare the plans

<a id="tab-5"></a>
**Table 5. Placement plans for Tokyo, 9 decisions, exactly 2 cells allowed**

| Plan | Switches | Score | People with signal | Rule kept? |
|---|---|---|---|---|
| Change nothing | `000000000` | -2.218 | 0% | no, 0 cells |
| One cell alone | `100000000` | -0.050 | 50.4% | no, 1 cell |
| Everything on | `111111111` | -26.449 | 100% | no, 9 cells |
| **Exact best** | `110000000` | **0.729** | **72.9%** | **yes** |
| AI plan | `110000000` | 0.729 | 72.9% | yes |
| Aer (simulator) | `110000000` | 0.729 | 72.9% | yes |
| IBM (real chip) | `110000000` | 0.729 | 72.9% | yes |

**What to learn:** before the failure 71.2% of the people had signal. Two well-placed cells give 72.9%, so the service is back. Nine cells would reach everyone, but that breaks the rule of using as few as possible.

<a id="sec-placement-edit"></a>

## 4.3 Edit: how many cells may you use?

<a id="tab-6"></a>
**Table 6. The best places when more cells are allowed**

| Cells allowed | Best places | People with signal | Extra signal |
|---|---|---|---|
| 1 | 1 | 50.4% | – |
| **2 (recorded)** | 1, 2 | 72.9% | +22.5 points |
| 3 | 2, 3, 4 | 84.4% | +11.5 points |
| 4 | 1, 3, 5, 6 | 89.8% | +5.4 points |
| 5 | 1, 3, 4, 5, 9 | 98.7% | +8.9 points |

**What to learn:** look at the step from 2 to 3 cells. The best plan does not just add a third cell. It moves away from place 1, which was the best single place. That is why choosing one by one is not always enough.

<a id="fig-goal-placement-edit"></a>

![Figure 11. Tower placement with 3 cells: place 1 is no longer used](manual-images/goal-placement-edit.jpg)

<a id="sec-placement-try"></a>

## 4.4 Try it in one minute

1. Click the card **Tower placement**.
2. Press **Change nothing**. All dots are red, and the striped red bar says that the plan breaks the rule.
3. Click number **1** on the map. Half of the people get signal.
4. Click number **2**. The bar turns green: this is the best plan for two cells.
5. Try 1 and 7 instead. The circles overlap, so fewer people are reached.
6. Move the slider to 3. Look at how the cells change their places.

**Say this to a judge:** “After a disaster we do not want the most towers. We want the fewest towers that bring the service back.”

**Be honest about:** where people live inside the city is assumed. The reach of a cell comes from the measured signal strength in the sheet.

<a id="sec-spectrum"></a>

# 5 Spectrum allocation

> **The question:** Which radio cells should get their own channel?

**Everyday picture.** Several groups talk in one room. If two loud groups move to different corners, they hear each other better. But each corner is smaller than the whole room.

<a id="sec-spectrum-see"></a>

## 5.1 What you see

The example uses Tokyo with 12 decisions. A wedge is one antenna of a big site; a small circle is a small cell. **Blue** uses the full 100 MHz band and is disturbed by all others. **Orange, green or purple** uses only one third of the band, but fewer neighbours disturb it. The bars show how fast each cell can be.

- **One switch:** give one cell its own part of the band, called a sub-band.
- **Score:** fair speed for all cells. A very slow cell costs many points, so nobody is forgotten.

<a id="fig-goal-spectrum-before"></a>

![Figure 12. Spectrum allocation before: everyone uses the full band, and Tokyo A is very slow](manual-images/goal-spectrum-before.jpg)

<a id="fig-goal-spectrum-after"></a>

![Figure 13. Spectrum allocation after: two cells get their own sub-band](manual-images/goal-spectrum-after.jpg)

<a id="sec-spectrum-plans"></a>

## 5.2 Compare the plans

<a id="tab-7"></a>
**Table 7. Spectrum plans for Tokyo, 12 decisions**

| Plan | Switches | Score | Weakest cell | Total speed |
|---|---|---|---|---|
| Change nothing | `000000000000` | 5.488 | 46.9 Mbps | 4,061 Mbps |
| Small cell 3 alone | `000000000100` | 5.468 | 46.9 Mbps | 3,948 Mbps |
| Everything on | `111111111111` | 5.044 | 54.3 Mbps | 2,583 Mbps |
| **Exact best** | `100000000100` | **5.607** | **102.3 Mbps** | **4,106 Mbps** |
| AI plan | `100000000111` | 5.569 | 53.6 Mbps | 3,919 Mbps |
| Aer (simulator) | `100000000100` | 5.607 | 102.3 Mbps | 4,106 Mbps |
| IBM (real chip) | `100000000111` | 5.569 | 53.6 Mbps | 3,919 Mbps |

**What to learn:** this is the best card to show why the problem is hard. Small cell 3 alone makes the score **worse**. Together with Tokyo A it gives the **best** plan. A simple rule that turns on one good switch after another finds no first step and stops at “change nothing”.

It also shows the limits of today's hardware. The simulator found the best plan. The real IBM chip did not, because its noise is too strong for this larger circuit.

<a id="sec-spectrum-edit"></a>

## 5.3 Edit: how loud are the neighbours?

<a id="tab-8"></a>
**Table 8. The best plan when the neighbour sites change their power**

| Neighbour power | Best plan | Weakest cell | Total speed | Demand served |
|---|---|---|---|---|
| -12 dB | `100000000100` | 74.0 Mbps | 2,865 Mbps | 86.0% |
| -4 dB | `100000000100` | 102.6 Mbps | 3,699 Mbps | 97.0% |
| **normal (recorded)** | `100000000100` | 102.3 Mbps | 4,106 Mbps | 96.5% |
| +8 dB | `100000000100` | 97.9 Mbps | 4,480 Mbps | 93.2% |
| +12 dB | `100000000100` | 73.1 Mbps | 4,371 Mbps | 83.4% |

**What to learn:** the best plan stays the same, so it is a stable choice. Louder neighbours make their own cells faster, but the weakest cell suffers. **dB** is the unit for power steps: +10 dB is ten times the power.

<a id="fig-goal-spectrum-edit"></a>

![Figure 14. Spectrum allocation with neighbours at +8 dB: the same plan is still the best](manual-images/goal-spectrum-edit.jpg)

<a id="sec-spectrum-try"></a>

## 5.4 Try it in one minute

1. Click the card **Spectrum allocation**.
2. Press **Change nothing**. Look at the short bar of **Tokyo A**: 47 Mbps.
3. Turn on **Small cell 3** alone. The score falls.
4. Now turn on **Tokyo A** too. The bar turns green and the weakest cell is more than twice as fast.
5. Turn on all switches. The total speed falls to 2,583 Mbps.
6. Move the slider and watch the bars.

**Say this to a judge:** “One change alone makes it worse, but two together make it best. That is exactly the kind of problem these methods are made for.”

**Be honest about:** the neighbour sites and small cells are assumed. The speeds come from a calculation, not from a measurement on the street.

<a id="sec-sheet"></a>

# 6 One-page summary

<a id="tab-9"></a>
**Table 9. The four cards in one view**

| Card | Question | Yes means | Good sign on the screen | Example: before → best |
|---|---|---|---|---|
| KPI optimisation | Which repairs? | make this repair | bars turn green | 0 → 9 of 10 bad KPIs repaired |
| Traffic routing | Which traffic moves? | use the second path | less red on the cables | 527 → 425 ms average delay |
| Tower placement | Where do cells go? | put a cell here | dots turn green | 0% → 72.9% of people with signal |
| Spectrum allocation | Who gets a channel? | use an own sub-band | the shortest bar grows | 46.9 → 102.3 Mbps for the weakest cell |

<a id="sec-show"></a>

## 6.1 Show it in three minutes

1. Open the page and click **Tower placement**. It is the easiest card to understand.
2. Press **Play story** and let it run to step 4. Read the words aloud.
3. Move the slider from 2 to 3 cells. Say: “The best places change completely.”
4. Click **Spectrum allocation**. Turn on Small cell 3 alone, then Tokyo A. Say: “Alone it is worse, together it is best.”
5. Press **Aer (simulator)**, then **IBM (real chip)**. Say: “The simulator finds the best plan. Today's real chip still makes mistakes.”
6. Scroll down and press **Run it live** to start a real run on the simulator.

<a id="sec-questions"></a>

## 6.2 Questions that judges may ask

<a id="tab-10"></a>
**Table 10. Short and honest answers**

| Question | Answer |
|---|---|
| Is the quantum computer running when I move a switch? | No. The browser calculates the picture and the score. **Run it live**, below the demo, runs the simulator. |
| Is quantum faster here? | No. With 9 or 12 decisions a normal computer checks every plan at once. We show that the method works and what noise does today. |
| Did you use a real quantum computer? | Yes. All 216 circuits ran on the IBM chip `ibm_fez`. The job numbers are on the page. |
| Is the data real? | The KPI measurements come from the project's Excel files. Cables, city districts and neighbour sites are assumed. |
| Why not switch on everything? | Because decisions overlap, disturb each other or break a rule. Try it: the score falls. |
| Does it change a real network? | No. It only gives advice. |

<a id="sec-words"></a>

## 6.3 Small word list

<a id="tab-11"></a>
**Table 11. Words used in the demo**

| Word | Meaning |
|---|---|
| Aer | A program that simulates a perfect quantum computer on a normal computer |
| Decision | One yes-or-no question; one switch; one qubit |
| Exact best | The plan with the highest score. All plans were checked |
| KPI | A number that shows how well the network works |
| Mbps, ms | Speed of data; time of delay |
| Noise | Small errors in a real quantum chip |
| Plan | One full set of switches |
| Recorded value | The value from the stored case, before you edit |
| Sub-band | One part of the radio band |
