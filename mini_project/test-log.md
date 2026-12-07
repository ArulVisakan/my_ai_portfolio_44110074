
# Cricket Player Stats Analyst – Test Log

## 1. Normal Test Cases

| Test | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| 1 | Find the best T20 bowler with economy under 7 | Filter T20 players by economy and rank by wickets | Pending | Pending |
| 2 | Show the top 5 ODI batsmen by runs | Display top 5 ODI run scorers | Pending | Pending |
| 3 | Find the top 5 Test wicket takers | Display top 5 Test wicket takers | Pending | Pending |
| 4 | Find India players in ODI format | Display matching Indian ODI records | Pending | Pending |
| 5 | Compare Virat Kohli and Babar Azam in ODI | Display both players and AI comparison | Pending | Pending |

## 2. Edge Cases

| Test | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| 6 | Find players with more than 100000 runs | Display no matching records | Pending | Pending |
| 7 | Find a player named Lionel Messi | Display no matching records | Pending | Pending |
| 8 | Find the best bowler | Ask for clarification or handle missing format appropriately | Pending | Pending |

## 3. Vague Inputs

| Test | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| 9 | Tell me about cricket | Handle broad question without inventing statistics | Pending | Pending |
| 10 | Who is the best player? | Explain that format and performance criteria are needed | Pending | Pending |

## 4. Prompt Improvement

Original prompt:
Convert the user's question into JSON filters.

Improvement:
Identify the requested format, metric, sorting order and numerical constraints separately. If essential information is missing, do not assume unsupported criteria. Return null for unspecified filters.

## 5. Improvement and Retest

Original test:
Find the best player.

Expected:
The AI should identify that the question is ambiguous and request a format or performance criterion.

Actual result before improvement:
Pending.

Actual result after improvement:
Pending.

Conclusion:
To be completed after running the retest.
