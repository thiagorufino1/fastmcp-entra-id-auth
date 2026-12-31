# Microsoft Entra ID setup

Step-by-step configuration of the app registration this server needs. Everything is done in the [Microsoft Entra admin center](https://entra.microsoft.com). Allow about 15 minutes.

**You need**

- Permission to register applications and to assign users to them (for example, the Cloud Application Administrator role).
- Entra ID P1 or P2 if you want to assign roles to groups. Without it, assign roles to users directly.

## 1. Register the application

1. Go to **Entra ID > App registrations > New registration**.
2. **Name**: for example, `mcp-example`.
3. **Supported account types**: *Accounts in this organizational directory only* (single tenant).
4. Leave **Redirect URI** empty and select **Register**.
5. On the **Overview** page, copy these two values into your `.env`:

   | Portal field | Variable |
   |---|---|
   | Directory (tenant) ID | `AZURE_TENANT_ID` |
   | Application (client) ID | `AZURE_CLIENT_ID` |

## 2. Expose the API

1. Open **Expose an API**.
2. Next to **Application ID URI**, select **Add**, keep the suggested `api://<client-id>` and save.
3. Select **Add a scope** and fill in:

   | Field | Value |
   |---|---|
   | Scope name | `access_as_user` |
   | Who can consent | Admins and users |
   | Admin consent display name | Access the MCP server |
   | Admin consent description | Allows the app to access the MCP server on behalf of the signed-in user. |
   | State | Enabled |

## 3. Request version 2 access tokens

1. Open **Manifest**.
2. Set `requestedAccessTokenVersion` to `2`, inside the `api` section, and save.

   ```json
   "api": {
       "requestedAccessTokenVersion": 2
   }
   ```

The server rejects version 1 tokens.

## 4. Create the App Roles

Open **App roles > Create app role** and create both roles.

| Display name | Value | Allowed member types | Description |
|---|---|---|---|
| MCP Read | `mcp-trc-read` | Users/Groups | Can use the MCP tools |
| MCP Admin | `mcp-trc-admin` | Users/Groups | Can use the MCP tools |

In this example both roles grant the same access. To use your own names, change them here and in [policy.py](../src/mcp_example/auth/policy.py).

## 5. Allow the app to request its own scope

1. Open **API permissions > Add a permission > My APIs**.
2. Choose this application, then **Delegated permissions > access_as_user > Add permissions**.
3. If your organization does not let users consent, select **Grant admin consent**.

## 6. Configure the sign-in mode

Do the part that matches `AUTH_MODE`.

### OAuth mode (default)

The server signs the user in on behalf of the MCP client.

1. Open **Authentication > Add a platform > Web**.
2. **Redirect URI**: `http://localhost:8000/auth/callback`. For a published server, use `<MCP_BASE_URL>/auth/callback`.
3. Open **Certificates & secrets > New client secret**.
4. Copy the **Value** column (not the Secret ID) into `AZURE_CLIENT_SECRET`. It is shown only once.

### JWT mode

The MCP client signs the user in and sends the access token to the server. No secret is needed.

1. Open **Authentication > Add a platform > Mobile and desktop applications**.
2. Add the redirect URI your client uses, for example `http://localhost`.
3. Configure the client to request the scope `api://<client-id>/access_as_user`.

## 7. Require assignment and grant access

1. Go to **Entra ID > Enterprise applications** and open the application.
2. In **Properties**, set **Assignment required?** to **Yes** and save.
3. Create one security group per role under **Entra ID > Groups**, and add the users as **direct** members. Members of nested groups do not get access.
4. Back in the enterprise application, open **Users and groups > Add user/group**, pick the group (or user), select the role and assign.

Role changes apply to new tokens only. Sign in again after changing them.

## 8. Check the result

In OAuth mode, `.env` also needs `FASTMCP_JWT_SIGNING_KEY`. It does not come from Entra: it is the key this server uses to sign its own tokens. Generate it with:

```sh
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Fill in the rest of `.env`, [start the server](../README.md#quick-start) and connect an MCP client to `http://localhost:8000/mcp`. After signing in, the client should list the four tools.

| Message or symptom | What to check |
|---|---|
| `AADSTS50011` redirect URI mismatch | Step 6. The URI must match exactly, including port and path. |
| `AADSTS50105` user is not assigned | Step 7. Assign the user or their group to a role. |
| `AADSTS65001` consent required | Step 5. Grant consent. |
| `AADSTS7000215` invalid client secret | Step 6. Use the secret **Value** and check that it has not expired. |
| Sign-in succeeds but the server returns 401 | Steps 3, 4 and 7. The token must be version 2 and carry the `access_as_user` scope and one of the roles. |

## Before production

- Use a separate app registration for each environment.
- Keep the client secret in a secret manager and set an expiration and rotation date.
- Remove redirect URIs you do not use.
