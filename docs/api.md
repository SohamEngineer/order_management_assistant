# API

The full documentation, with request bodies, rules and example responses, is the Postman collection
[restaurant-api.postman_collection.json](restaurant-api.postman_collection.json).

## Use it in Postman

1. In Postman, choose **Import** and select the file.
2. Open the collection's **Variables** tab. Fill in `admin_email` and `admin_password` for the admin requests.
   Never commit or share a collection that contains your real password.
3. Start the backend (`run-dev.cmd`). It must answer at `http://localhost:8000`.
4. Run **Authentication > Register** once, then **Log in**. For the admin folders, run **Admin > Log in as admin**.

Tokens are saved automatically and are valid for 15 minutes. After a `401`, log in again.

With the backend running, the same endpoints can also be tried at `http://localhost:8000/docs`.

## Endpoints

| Method | URL | Purpose | Access |
|---|---|---|---|
| GET | `/health/live` | Is the server running? | Public |
| GET | `/health/ready` | Is the database reachable? | Public |
| POST | `/api/v1/auth/register` | Create a customer account | Public |
| POST | `/api/v1/auth/login` | Get an access token and the refresh cookie | Public |
| POST | `/api/v1/auth/refresh` | Get a new access token | Refresh cookie |
| POST | `/api/v1/auth/logout` | End the session | Refresh cookie |
| GET | `/api/v1/auth/me` | My profile | Signed in |
| PATCH | `/api/v1/auth/me` | Update my profile | Signed in |
| POST | `/api/v1/auth/change-password` | Change my password | Signed in |
| GET | `/api/v1/menu` | List, search, filter and sort the menu | Public |
| GET | `/api/v1/menu/{item_id}` | One dish | Public |
| GET | `/api/v1/categories` | Active categories | Public |
| GET | `/api/v1/admin/ping` | Check admin access | Admin |
| GET | `/api/v1/admin/menu` | All items, also hidden ones | Admin |
| POST | `/api/v1/admin/menu` | Create an item | Admin |
| GET | `/api/v1/admin/menu/{item_id}` | One item | Admin |
| PUT | `/api/v1/admin/menu/{item_id}` | Update an item | Admin |
| DELETE | `/api/v1/admin/menu/{item_id}` | Hide an item | Admin |
| PATCH | `/api/v1/admin/menu/{item_id}/availability` | Mark an item as available or sold out | Admin |
| POST | `/api/v1/admin/menu/{item_id}/image` | Upload a photo | Admin |
| GET | `/api/v1/admin/categories` | All categories, also hidden ones | Admin |
| POST | `/api/v1/admin/categories` | Create a category | Admin |
| PUT | `/api/v1/admin/categories/{category_id}` | Update a category | Admin |
| DELETE | `/api/v1/admin/categories/{category_id}` | Delete an empty category | Admin |
| PATCH | `/api/v1/admin/categories/{category_id}/status` | Hide or show a category | Admin |

## Conventions

- Request bodies are JSON, except the photo upload, which is form data with the field `file`.
- Protected endpoints need the header `Authorization: Bearer <access_token>`.
- Prices are text such as `"6.50"`. Times are in UTC.
- Unknown fields in a request body are refused with `422`.
- Every response has an `X-Request-ID` header. The same ID is in the server log.
- Every error has this shape:

```json
{
  "error": {
    "code": "menu_item_not_found",
    "message": "Menu item not found.",
    "details": [],
    "request_id": "8c9a78100d67424695107ae828460aa6"
  }
}
```
