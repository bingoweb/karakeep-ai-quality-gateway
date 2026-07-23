# Karakeep API Compatibility

The list automation uses these documented endpoints:

| Method | Endpoint | Use |
|---|---|---|
| `GET` | `/api/v1/lists` | Read manual and smart lists |
| `POST` | `/api/v1/lists` | Create a missing manual list |
| `GET` | `/api/v1/bookmarks` | Read paginated bookmarks and AI tags |
| `GET` | `/api/v1/lists/:listId/bookmarks` | Read existing membership |
| `PUT` | `/api/v1/lists/:listId/bookmarks/:bookmarkId` | Add missing membership |

Official documentation:

- <https://docs.karakeep.app/api/list-lists/>
- <https://docs.karakeep.app/api/create-list/>
- <https://docs.karakeep.app/api/list-bookmarks/>
- <https://docs.karakeep.app/api/get-list-bookmarks/>
- <https://docs.karakeep.app/api/add-bookmark-to-list/>

The API requires a Bearer token and uses cursor-based pagination. The package
was prepared against documentation showing Karakeep v0.32.0 / API 1.0.0.

Before supporting a later incompatible API version, add tests for response
shape and pagination rather than silently accepting missing fields.
