# Demo script

Target 2:45 to 2:55. Press "Reset demo" before recording. The values below come from the saved
scenarios, so they will match what you see.

| Time | On screen | Say |
| --- | --- | --- |
| 0:00-0:15 | The answer at the top of the page | "It's a cold morning. You want to take your grandmother outside for half an hour of sun, without steps. Which bench, and when do you leave?" |
| 0:15-0:42 | The visit form; "Invented courtyard" label | "This sample courtyard is invented, and the app says so. We start at the main gate, after nine, back by eleven, 30 minutes of sun, no steps." |
| 0:42-1:20 | Press "Find a seat". Move the time slider from 08:00 to 11:00 | "Leave at 9:00, Neem bench until 9:32. The yellow ground is in the sun. Striped ground depends on a building height we don't know exactly, so we never promise it." |
| 1:20-1:50 | Close "Garden ramp", then also "East walk", then "Gate walk" | "Close the ramp and it finds another step-free route. Close that too and it moves you to the Gate bench and tells you to wait until 9:44 for the shadow to pass. Close the gate and it says no seat fits, and why." |
| 1:50-2:13 | Undo. Show the comparison table | "The nearest bench, with the same request, gives zero minutes of sun. This one gives thirty." |
| 2:13-2:38 | AWS console: the API, the Lambda log line, the metric. Then the test output | "API Gateway passes the request to one Lambda function. DynamoDB keeps each day's shadows. CloudWatch shows this request. The tests compare our sun positions with a separate published algorithm." |
| 2:38-2:55 | Live link and repository | "SunPocket. Find the sun before it moves." |

Before recording:

- Record the AWS section only if it is deployed. Otherwise show the template and `sam build`, and say:
  "The live site runs our Python planner in the browser. The same code is packaged for AWS Lambda, but
  we have not deployed it there."
- The live link is https://sesank09.github.io/sunpocket/. Open it once beforehand so it starts quickly.
- Add captions and check them.
- Open the video link in a signed-out browser.
