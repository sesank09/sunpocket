# Deploying SunPocket

This creates billable resources in your AWS account, though a demo should use very little. Never commit
or share keys, passwords or sign-in codes.

## 1. Install the tools

Python 3.14, Node 22 or later, and the AWS and SAM command-line tools. On Windows:

```
winget install --id Amazon.AWSCLI -e
winget install --id Amazon.SAM-CLI -e
winget install --id Python.Python.3.14 -e
winget install --id OpenJS.NodeJS.LTS -e
```

Open a new terminal afterwards. `python --version` should say 3.14.

## 2. Sign in

```
aws login --region ap-south-1
aws sts get-caller-identity
```

Your browser opens for you to approve. Stop if the second command shows an account you did not expect.

If an IAM user gets "access denied", the account owner must attach `SignInLocalDevelopmentAccess` and
permission to create the resources below. `AdministratorAccess` covers them all; remove it afterwards.

## 3. Deploy

```
git clone https://github.com/sesank09/sunpocket
cd sunpocket
python scripts/deploy.py
```

Add `--budget-email you@example.com` for a warning as spending nears 5 USD a month. It is a warning, not
a cap.

The script shows the account and asks before it creates anything. Then it:

1. creates an Amplify app, to get the website's address;
2. builds and deploys the API with SAM, allowing only that address to call it from a browser;
3. builds the website with the API's address and uploads it;
4. checks that the page loads and may call the API, runs every saved scenario, and records latency in
   `docs/evidence/aws-api.json`.

Stop `npm run dev` first if it is running, because the script reinstalls the frontend packages.

It ends with the website link. If a step fails, fix the error it shows and run it again.

## 4. Check it as a guest

Open the link in a private window, on a computer and on a phone:

- A plan appears without signing in.
- Closing "Garden ramp" changes the route. "Reset demo" brings it back.
- The browser console shows no CORS errors.

## 5. Record it

Add the link to the README, update `docs/validation.md` and `docs/claims.md` with the results in
`docs/evidence/aws-api.json`, and commit them from your own GitHub account.

## Watching it

- Logs: CloudWatch log group in the stack's `LogGroupName` output. One JSON line per request.
- Metrics: `SunPocket` namespace (`DurationMs`, `ClientErrors`, `ServerErrors`, by `Route`).
- Alarms: one for planner errors, one for Lambda failures. They change state but notify nobody until
  you add an SNS topic.
- Limits: 10 requests a second, bursts of 20, 16 KB per request, 10 second timeout.

## Changing the site model

The API uses its bundled copy of the model. To store one in DynamoDB instead, install boto3 and run
`python scripts/seed_table.py <TableName> --region ap-south-1`. A stored model replaces the bundled one,
so seed again after you change `data/demo-courtyard.json`.

## Deploying from GitHub instead

The repository owner can connect it in Amplify Hosting, with the monorepo folder `frontend` and the
variable `VITE_API_BASE` set to the `ApiUrl` output. Amplify reads [`amplify.yml`](../amplify.yml). Set
the stack's `AllowedOrigin` to the new address afterwards.

## Removing it

```
sam delete --stack-name sunpocket --region ap-south-1
```

This also deletes the table and logs. Delete the Amplify app in its console, then run `aws logout`.

## If you cannot deploy

Use the GitHub Pages site the README links to, and say in the demo that it does not run on AWS. With Docker
installed, `sam build --template infra/template.yaml` then `sam local start-api --port 8787` runs the
same function in a Lambda container. The server in `backend/local_server.py` is not AWS, so do not
present it as AWS.
