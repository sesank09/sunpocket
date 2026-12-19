# Deploying SunPocket

You need an AWS account, the AWS CLI, the SAM CLI and Python 3.14. These steps create billable
resources, though a demo should use very little. Run everything from the repository root.

## 1. Check who you are

```
aws sts get-caller-identity
```

Stop if this is not the account you expect. Never commit credentials.

## 2. Deploy the API

```
sam build --template infra/template.yaml
sam deploy --guided --stack-name sunpocket --region ap-south-1 --capabilities CAPABILITY_IAM
```

Answers for the guided questions:

| Question | Answer |
| --- | --- |
| `AllowedOrigin` | Keep `http://localhost:5173` for now. Step 5 changes it. |
| `BudgetEmail` | Your address, for a spending warning. It is a warning, not a cap. |
| "has no authentication. Is this okay?" (asked once per route) | `y`. The guest demo has no login. |

Note the `ApiUrl` and `TableName` outputs.

## 3. Check it

```
python scripts/smoke.py <ApiUrl> --samples 100 --out docs/evidence/aws-api.json
```

This runs every saved scenario against the live API and records latency.

## 4. Load the site model (optional)

```
python scripts/seed_table.py <TableName> --region ap-south-1
```

The API already has a bundled copy of the model. A stored model replaces it, so seed again after
you change `data/demo-courtyard.json`.

## 5. Deploy the frontend

1. Push the repository to GitHub.
2. In Amplify Hosting, create an app from the repository and choose the monorepo folder `frontend`.
   Amplify reads [`amplify.yml`](../amplify.yml).
3. Add the environment variable `VITE_API_BASE` with the `ApiUrl` value. The build stops without it.
4. Deploy, and copy the site address, for example `https://main.abc123.amplifyapp.com`.
5. Allow that origin, with no slash at the end:

```
sam deploy --stack-name sunpocket --region ap-south-1 --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides AllowedOrigin=https://main.abc123.amplifyapp.com
```

If you set `BudgetEmail` in step 2, add `BudgetEmail=<address>` to the same list.

## 6. Check it as a guest

Open the site in a private window, on a computer and on a phone:

- A plan appears without signing in.
- Closing "Garden ramp" changes the route. "Reset demo" brings it back.
- The browser console shows no CORS errors.

## Watching it

- Logs: CloudWatch log group in the `LogGroupName` output. One JSON line per request.
- Metrics: `SunPocket` namespace (`DurationMs`, `ClientErrors`, `ServerErrors`, by `Route`).
- Alarms: one for planner errors, one for Lambda failures. They change state but notify nobody until
  you add an SNS topic.
- Limits: 10 requests a second, bursts of 20, 16 KB per request, 10 second timeout.

## Removing it

```
sam delete --stack-name sunpocket --region ap-south-1
```

This also deletes the table and logs. Delete the Amplify app separately.

## If you cannot deploy

Run it locally as the README describes, and say in the demo that it is running locally. With Docker
installed, `sam build` then `sam local start-api --port 8787` runs the same function in a Lambda
container. The local server in `backend/local_server.py` is not AWS, so do not present it as AWS.
