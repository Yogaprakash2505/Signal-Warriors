# Speaker Notes: Quantum Experiments Demo

**What to click, what to say, and what to remember · for the 15-minute demo video**

- **Version:** 1.0
- **Date:** 26 December 2026
- **Video:** `demo_video/Signal-Warriors-Quantum-Experiments-15min-demo.mp4`, 14 minutes
- **For:** the person who presents the page live or explains the video

> **Do** is the action on the screen. **Say** is the full text of the voice. **Remember** is the one point that must stay in the head.

**How to use these notes.** Play the video and follow the times. Or present the page live: do the action, then say the text in your own words.

<a id="sec-ready"></a>

# 1 Before you start

<a id="sec-check"></a>

## 1.1 Checklist

1. Start the API and the dashboard, and open `http://127.0.0.1:5173/#/experiments`.
2. Press **Run it live** once before the audience comes. The first run after a start is slow, because it reads the Excel files.
3. Close `.env` and every window with keys or codes.
4. Set the browser to full screen with **F11**.
5. Do not start a new IBM run. It uses your free quantum minutes. The recorded results are real.

<a id="sec-numbers"></a>

## 1.2 The numbers to know by heart

<a id="tab-1"></a>
**Table 1. The three shot counts: KPI optimisation, Tokyo, 9 qubits**

| | 256 shots | 512 shots | 1,024 shots |
|---|---|---|---|
| Best plan on Aer | 159 times = 62.1% | 322 times = 62.9% | 670 times = 65.4% |
| Best plan on IBM | 26 times = 10.2% | 53 times = 10.4% | 96 times = 9.4% |
| How exact is the Aer value? | about ± 6 points | about ± 4 points | about ± 3 points |
| Quantum time of the IBM job with 72 circuits | 9 s | 15 s | 28 s |

<a id="tab-2"></a>
**Table 2. The harder case: KPI optimisation, Tokyo, 12 qubits**

| | 256 shots | 512 shots | 1,024 shots |
|---|---|---|---|
| Aer | best plan found | best plan found | best plan found |
| IBM | 4.0% below the best | 3.5% below the best | best plan found, 4 times |

<a id="tab-3"></a>
**Table 3. All goals and sheets: best plans found in 72 problems**

| | 256 shots | 512 shots | 1,024 shots |
|---|---|---|---|
| Aer (simulator) | 72 | 71 | 71 |
| IBM (real chip) | 37 | 46 | 53 |
| Random guessing, expected | about 21 | about 32 | about 44 |

**The message:** more shots make the answer more certain. They do not make the machine better. They matter most when the signal is weak, as on the real chip with 12 qubits.

<a id="sec-notes"></a>

# 2 The notes, step by step

<a id="sec-s0"></a>

## 2.1 Welcome (0:00 to 0:22)

**0:00** · **Do:** Show the title. Wait until everybody is ready.

**Say:** “Welcome. This is a complete demo of the Quantum Experiments page. In about fifteen minutes, I will show you every part, and I will change every setting. We test four telecom problems on a quantum simulator, and on a real IBM quantum computer.”

> **Remember:** One page, four problems, two quantum machines

<a id="sec-s1"></a>

## 2.2 Overview (0:22 to 1:39)

<a id="fig-demo-01"></a>

![Figure 1. Overview](manual-images/demo-01.jpg)

**0:22** · **Do:** Point at the four counters from left to right.

**Say:** “At the top, there are four counters. We made 216 runs on the simulator Qiskit Aer, and the same 216 runs on real IBM hardware. We also asked an AI model for 72 plans. And we used nine Excel sheets, with 50,000 phone measurements.”

> **Remember:** 4 goals × 9 sheets × 2 sizes × 3 shot counts = 216

**0:47** · **Do:** Point at each card while you name it.

**Say:** “Below are the four goals. KPI optimisation: which repairs should we make? Traffic routing: which traffic should take another path? Tower placement: where do emergency cells help most? And spectrum allocation: which radio cells get their own channel?”

> **Remember:** All four goals have the same shape: a list of yes-or-no decisions

**1:10** · **Do:** Open “How it works” on the first card.

**Say:** “Every card has a part called, how it works. Let us open it. Here you can read the exact problem, the input data, what one qubit means, the rules, how the score is calculated, and the limits. Nothing is hidden.”

> **Remember:** One decision is one qubit: 1 = do it, 0 = do not

**1:31** · **Do:** Open the other three cards, then close all of them.

**Say:** “The other three cards have the same structure. So you can compare the four goals easily.”

> **Remember:** Same structure, same way of scoring

<a id="sec-s2"></a>

## 2.3 Goal 1: KPI optimisation (1:39 to 2:35)

<a id="fig-demo-02"></a>

![Figure 2. Goal 1: KPI optimisation](manual-images/demo-02.jpg)

**1:39** · **Do:** Click the card KPI optimisation, then “Change nothing”.

**Say:** “When we click a card, its live demo opens. Goal one, KPI optimisation. These are the three worst time windows in Tokyo, with ten bad KPIs. All bars are red, because no repair is switched on.”

> **Remember:** Red bar = bad KPI. It turns green when it is repaired

**1:59** · **Do:** Press “Exact best”.

**Say:** “The exact best plan uses only seven of nine repairs, and it fixes nine of ten KPIs. The score is 30.76. If we switch on everything, the score falls, because repairs cost work, and some do not fit together.”

> **Remember:** The best plan is not the plan with the most repairs

**2:20** · **Do:** Move the slider to 40%. Then press “Recorded value”.

**Say:** “We can also edit the problem. If the KPIs are only forty percent as bad, only four repairs are worth the work. Everything is calculated again at once.”

> **Remember:** The best plan follows the data

<a id="sec-s3"></a>

## 2.4 Goal 2: Traffic routing (2:35 to 3:10)

<a id="fig-demo-03"></a>

![Figure 3. Goal 2: Traffic routing](manual-images/demo-03.jpg)

**2:35** · **Do:** Click the card Traffic routing, then “Change nothing”.

**Say:** “Goal two, traffic routing. Each line is a cable. The cable from Mumbai to the core is 181% full.”

> **Remember:** The number on a cable shows how full it is

**2:47** · **Do:** Press “Exact best” and point at the delay.

**Say:** “The best plan moves eight of nine traffic groups to a second path. The average delay falls from 527 to 425 milliseconds.”

> **Remember:** About 100 ms less delay, but some cables stay too full

**3:02** · **Do:** Move the slider to 4,000 Mbps.

**Say:** “If we make the busiest cable wider, only six groups must take the longer way.”

> **Remember:** Good routing cannot replace missing capacity

<a id="sec-s4"></a>

## 2.5 Goal 3: Tower placement (3:10 to 3:46)

<a id="fig-demo-04"></a>

![Figure 4. Goal 3: Tower placement](manual-images/demo-04.jpg)

**3:10** · **Do:** Click the card Tower placement, then “Change nothing”.

**Say:** “Goal three, tower placement. The main tower has failed. Every red dot is a place where people have no signal.”

> **Remember:** A disaster case: use as few cells as possible

**3:21** · **Do:** Press “Exact best”.

**Say:** “With two emergency cells, 72.9% of the people have signal again. That is even a little more than before the failure.”

> **Remember:** Before the failure it was 71.2%

**3:33** · **Do:** Move the slider from 2 to 3. Point at place 1.

**Say:** “If three cells are allowed, the best plan changes completely. It does not use place number one any more, although that was the best single place.”

> **Remember:** Choosing one after another is not always the best way

<a id="sec-s5"></a>

## 2.6 Goal 4: Spectrum allocation (3:46 to 4:23)

<a id="fig-demo-05"></a>

![Figure 5. Goal 4: Spectrum allocation](manual-images/demo-05.jpg)

**3:46** · **Do:** Click the card Spectrum allocation, then “Change nothing”.

**Say:** “Goal four, spectrum allocation. All antennas are blue, so all of them share the same radio band. The weakest cell reaches only 47 megabits per second.”

> **Remember:** This case has 12 decisions, so 4,096 possible plans

**4:02** · **Do:** Turn on Small cell 3. Wait. Then turn on Tokyo A.

**Say:** “We give small cell three its own channel. The score goes down. Then we also change the antenna Tokyo A. Now it is the best plan, and the weakest cell is twice as fast. One change alone is bad, but both together are the best.”

> **Remember:** This is why such problems are hard: decisions influence each other

<a id="sec-s6"></a>

## 2.7 The settings (4:23 to 5:39)

<a id="fig-demo-06"></a>

![Figure 6. The settings](manual-images/demo-06.jpg)

**4:23** · **Do:** Open the list. Choose Mumbai, then all locations, then Tokyo.

**Say:** “Now we come to the real experiment. Here are all the settings. First, the workbook sheet. We can choose one of eight cities, or all eight locations together.”

> **Remember:** Every sheet was tested. The data comes from the Excel files

**4:38** · **Do:** Point at 9 and 12.

**Say:** “Second, the number of qubits. Nine qubits mean nine decisions, and 512 possible plans. Twelve qubits mean twelve decisions, and 4,096 plans.”

> **Remember:** Three more qubits give eight times more plans

**4:55** · **Do:** Point at the three shot buttons.

**Say:** “Third, the number of shots. 256, 512, or 1,024. One shot is one measurement. A quantum computer gives one random answer per measurement, so we must measure many times.”

> **Remember:** Shots are the number of measurements, not the size of the data

**5:17** · **Do:** Click “IBM hardware” to show the message, then go back to Aer.

**Say:** “And fourth, the machine. Qiskit Aer is a perfect simulator on this computer. IBM hardware is the real chip. A new IBM run uses our free quantum minutes, so it needs a sign in. That is why we use the recorded IBM results today.”

> **Remember:** The IBM results on the page are real and recorded

<a id="sec-s7"></a>

## 2.8 256, 512 and 1,024 shots, one by one (5:39 to 7:14)

<a id="fig-demo-07"></a>

![Figure 7. 256, 512 and 1,024 shots, one by one](manual-images/demo-07.jpg)

**5:39** · **Do:** Choose 256. Press “Run it live”.

**Say:** “Let us run all three shot counts, one by one. We start with 256 shots, in Tokyo, with nine qubits. We press, run it live. The eight small boxes are the eight learning rounds.”

> **Remember:** Eight learning rounds, then one final measurement

**5:58** · **Do:** Scroll to “What was measured”. Point at the row with the star.

**Say:** “Here is the result for 256 shots. On Aer, the best plan came up 159 times. That is 62%. On the real IBM chip, 26 times. That is ten percent.”

> **Remember:** Aer: 159 of 256. IBM: 26 of 256

**6:19** · **Do:** Choose 512. Press “Run it live”.

**Say:** “Now 512 shots. The same problem, the same circuit method. We only measure twice as often.”

> **Remember:** Only the number of measurements changes

**6:30** · **Do:** Scroll to the chart again.

**Say:** “With 512 shots, Aer found the best plan 322 times. That is 63%. IBM found it 53 times. Again about ten percent.”

> **Remember:** Aer: 322 of 512. IBM: 53 of 512

**6:48** · **Do:** Choose 1,024. Press “Run it live”.

**Say:** “And now 1,024 shots. This is the most careful measurement.”

> **Remember:** Four times more measurements than in run 1

**6:56** · **Do:** Scroll to the chart again.

**Say:** “With 1,024 shots, Aer found the best plan 670 times. That is 65%. IBM found it 96 times. That is nine percent.”

> **Remember:** Aer: 670 of 1,024. IBM: 96 of 1,024

<a id="sec-s8"></a>

## 2.9 What is the difference? KPI, Tokyo, 9 qubits (7:14 to 8:15)

<a id="fig-demo-08"></a>

![Figure 8. What is the difference? KPI, Tokyo, 9 qubits](manual-images/demo-08.jpg)

**7:14** · **Do:** Show the comparison. Let people read the three columns.

**Say:** “So what is the difference? Look at the percentages. They are almost the same. More shots do not make the quantum computer better. The machine is the same. We only look more often.”

> **Remember:** The share stays the same: about 63% on Aer, about 10% on IBM

**7:31** · **Do:** Point at the row “How exact is it?”.

**Say:** “What changes is how sure we are. With 256 shots, the measured value can easily be wrong by six percentage points. With 512 shots, by four points. With 1,024 shots, by only three points.”

> **Remember:** Four times more shots make the result twice as exact

**7:54** · **Do:** Point at the last row.

**Say:** “The price is time. On the real chip, the job with 256 shots needed nine seconds of quantum time. 512 shots needed fifteen seconds. And 1,024 shots needed 28 seconds.”

> **Remember:** 9 s, 15 s and 28 s for a job with 72 circuits

<a id="sec-s9"></a>

## 2.10 12 qubits: where shots really matter (8:15 to 9:07)

<a id="fig-demo-09"></a>

![Figure 9. 12 qubits: where shots really matter](manual-images/demo-09.jpg)

**8:15** · **Do:** Choose 12 qubits and 256 shots. Run. Look at the IBM column.

**Say:** “Now a harder test. We switch to twelve qubits. The noise on the real chip is much stronger here, so the number of shots becomes important. First, 256 shots.”

> **Remember:** IBM is 4.0% below the best plan

**8:32** · **Do:** Choose 512. Run. Look at the IBM column again.

**Say:** “Aer finds the best plan easily. But IBM does not find it. Its best answer is four percent worse. With 512 shots, it is still three and a half percent worse.”

> **Remember:** IBM is 3.5% below the best plan

**8:50** · **Do:** Choose 1,024. Run. The IBM column now says “Yes”.

**Say:** “With 1,024 shots, the real chip finally finds the best plan. It appeared only four times in 1,024 measurements. So here, more shots made the difference.”

> **Remember:** Seen 4 times in 1,024 shots: a very weak signal

<a id="sec-s10"></a>

## 2.11 All goals and sheets together: 72 runs for each shot count (9:07 to 9:48)

<a id="fig-demo-10"></a>

![Figure 10. All goals and sheets together: 72 runs for each shot count](manual-images/demo-10.jpg)

**9:07** · **Do:** Point at the Aer row.

**Say:** “And here are all goals and all sheets together. Aer finds almost every best plan, already with 256 shots. So on a perfect machine, more shots are not needed.”

> **Remember:** Aer: 72, 71 and 71 of 72

**9:24** · **Do:** Point at the IBM row, then at the guessing row.

**Say:** “On the real chip, more shots help. 37, then 46, then 53 best plans of 72. But be careful. Random guessing also gets better with more tries: 21, 32, 44. So we always compare with luck.”

> **Remember:** The chip is better than luck, but the distance does not grow

<a id="sec-s11"></a>

## 2.12 Reading one result (9:48 to 10:44)

<a id="fig-demo-11"></a>

![Figure 11. Reading one result](manual-images/demo-11.jpg)

**9:48** · **Do:** Go back to 9 qubits and 1,024 shots. Show the table.

**Say:** “Let us read one result completely. This table compares five methods. The simulator, the real chip, the AI plan, a simple rule, and the exact answer. You see the score, if it is the best possible one, if the rules are kept, and the time.”

> **Remember:** The same code grades all five methods

**10:10** · **Do:** Point at the AI column.

**Say:** “Here the AI plan is 44% below the best plan. To be fair: it was a small AI model, and it had only one try.”

> **Remember:** Small model, one quick try. A bigger model may be better

**10:22** · **Do:** Scroll to the circuit, then to the learning rounds.

**Say:** “This is the real circuit. Every line is one decision. The blue links are the problem, and the orange links are correction gates. Below, you see how the method learns. It starts with two percent, and after three rounds it is above sixty percent.”

> **Remember:** The method learns only from its own scores, never from the best answer

<a id="sec-s12"></a>

## 2.13 The experiment matrix (10:44 to 11:28)

<a id="fig-demo-12"></a>

![Figure 12. The experiment matrix](manual-images/demo-12.jpg)

**10:44** · **Do:** Click 256, 512 and 1024 in the matrix.

**Say:** “The matrix shows all runs at once. Each cell tells you how many shots gave the best plan. We look at the simulator first, with 256, 512, and 1,024 shots. The colours stay almost the same.”

> **Remember:** A stronger colour means more shots with the best plan

**11:06** · **Do:** Click IBM. Then click 256, 512 and 1024 again.

**Say:** “Now we switch to IBM, and we go through the three shot counts again. The colours are pale. The first row, the KPI problem with nine qubits, is the strongest one.”

> **Remember:** This is the noise of today’s quantum chips

**11:22** · **Do:** Click one cell, for example Spectrum, Tokyo, 9 qubits.

**Say:** “You can click any cell, and this experiment opens above.”

> **Remember:** Every single result can be checked

<a id="sec-s13"></a>

## 2.14 Verdict and other results (11:28 to 12:40)

<a id="fig-demo-13"></a>

![Figure 13. Verdict and other results](manual-images/demo-13.jpg)

**11:28** · **Do:** Show the table and read the first two findings.

**Say:** “The next part answers the big question. When is quantum better than AI? On the simulator, quantum was better than the small AI model in 46 of 72 problems, and never worse. But this is not a quantum advantage. A normal computer checks every plan in milliseconds.”

> **Remember:** Say it honestly: a normal computer is faster here

**11:53** · **Do:** Point at the three job numbers.

**Say:** “Here are the three real IBM jobs, with their job numbers. One job for each shot count.”

> **Remember:** Proof that we used real hardware

**12:02** · **Do:** Scroll through the table.

**Say:** “Then comes the KPI forecast. It is a normal method, and it is about as good as simply using the average. We show this weak result too.”

> **Remember:** Quantum does not predict the KPIs

**12:15** · **Do:** Scroll to the times, then to the attack table.

**Say:** “After that, the post quantum cryptography. Locking a file takes about 0.1 milliseconds. And all nine attacks of our laboratory were stopped.”

> **Remember:** This protects the data. It does not improve the network

**12:30** · **Do:** Scroll to the workbook table.

**Say:** “At the end you find the list of all workbooks. All nine sheets were used. No values were missing.”

> **Remember:** The combined sheet holds the same rows again, so it is no extra proof

<a id="sec-s14"></a>

## 2.15 Useful buttons (12:40 to 12:55)

<a id="fig-demo-14"></a>

![Figure 14. Useful buttons](manual-images/demo-14.jpg)

**12:40** · **Do:** Show the buttons. Turn the recording view on and off.

**Say:** “There are three more useful buttons. You can download this case, or all results as a table. And the recording view hides everything else, so it is easy to film.”

> **Remember:** Everybody can check our numbers

<a id="sec-s15"></a>

## 2.16 Summary (12:55 to 13:51)

<a id="fig-demo-15"></a>

![Figure 15. Summary](manual-images/demo-15.jpg)

**12:55** · **Do:** Speak slowly. This is the main message about shots.

**Say:** “Let us repeat the most important points. One. More shots make us more sure, but they do not make the machine better. They matter most when the signal is weak.”

> **Remember:** Shots = certainty

**13:10**

**Say:** “Two. The simulator found the best plan in 214 of 216 runs.”

> **Remember:** The method works on a perfect machine

**13:19**

**Say:** “Three. The real IBM chip found it in 136 runs. Pure luck would give about 96. So the effect is real, but noise makes it weak.”

> **Remember:** The real chip is better than luck

**13:35** · **Do:** Thank the audience. Ask for questions.

**Say:** “Four. For small problems, a normal computer is still the best choice. Our project shows honestly where quantum computing is today. Thank you for watching.”

> **Remember:** Honest results are our strength

<a id="sec-qa"></a>

# 3 Questions and short answers

<a id="tab-4"></a>
**Table 4. Questions that the audience may ask**

| Question | Answer |
|---|---|
| What is a shot? | One measurement of the quantum circuit. It gives one plan |
| Why 256, 512 and 1,024? | They double each time, so we can see what more measurements change |
| Which shot count is best? | On Aer, 256 is enough. On the real chip, 1,024 is better, because the signal is weak |
| Why does the percentage not grow with more shots? | The circuit is the same. More shots only measure the same percentage more exactly |
| Why did IBM fail with 256 and 512 shots at 12 qubits? | The best plan came up only about 4 times in 1,024 shots. With fewer shots you can easily miss it |
| Do more shots always help? | No. For Tokyo spectrum with 12 qubits, IBM found the best plan with 512 shots, but not with 1,024. With such a weak signal, luck decides |
| Is the live run a real quantum run? | The live run uses Aer, a simulator. The orange IBM values are real, recorded results |
| Is quantum faster than a normal computer here? | No. For 512 or 4,096 plans, a normal computer checks everything in milliseconds |

<a id="sec-short"></a>

# 4 If you have only three minutes

1. Show the four cards. Say: “Four telecom problems, always yes-or-no decisions.”
2. Open Tower placement and move the slider from 2 to 3 cells.
3. Run 256, 512 and 1,024 shots with 9 qubits. Say: “The percentage stays the same. We only become more certain.”
4. Switch to 12 qubits. Say: “On the real chip, only 1,024 shots found the best plan.”
5. End with: “The simulator found 214 of 216 best plans, the real chip 136, and luck would find about 96.”
