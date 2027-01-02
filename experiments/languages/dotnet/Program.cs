// Creates and reads notes like template-postgres, with ASP.NET Core and Npgsql: notes that belong to the caller.
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.HttpLogging;
using Npgsql;

var builder = WebApplication.CreateSlimBuilder(args);
builder.WebHost.UseUrls($"http://127.0.0.1:{Environment.GetEnvironmentVariable("PORT")}");
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning);
builder.Logging.AddFilter("Microsoft.AspNetCore.HttpLogging", LogLevel.Information);
builder.Services.AddHttpLogging(log =>
{
    log.LoggingFields = HttpLoggingFields.RequestMethod | HttpLoggingFields.RequestPath | HttpLoggingFields.ResponseStatusCode | HttpLoggingFields.Duration;
    log.CombineLogs = true;
});
builder.Services.ConfigureHttpJsonOptions(json =>
{
    json.SerializerOptions.TypeInfoResolverChain.Insert(0, Json.Default);
    json.SerializerOptions.Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping;
});

// Npgsql does not read the postgres:// form.
var url = new Uri(Environment.GetEnvironmentVariable("DATABASE_URL")!);
var login = url.UserInfo.Split(':');
await using var db = NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
{
    Host = url.Host, Port = url.Port, Database = url.AbsolutePath[1..],
    Username = Uri.UnescapeDataString(login[0]), Password = Uri.UnescapeDataString(login[1]),
    SslMode = SslMode.Disable, MaxPoolSize = 10, MaxAutoPrepare = 10, AutoPrepareMinUsages = 2,
    // Otherwise each request also resets its connection, which the drivers of the other languages do not do.
    NoResetOnClose = true,
});

var tokens = Environment.GetEnvironmentVariable("API_TOKENS")!.Split(',').Select(entry => entry.Split('=', 2))
    .Select(pair => (User: pair[0], Token: Encoding.UTF8.GetBytes(pair[1]))).ToArray();

var app = builder.Build();
app.UseHttpLogging();

// Checks the origin and the token before anything reads the body.
app.Use(async (context, next) =>
{
    if (context.Request.Headers.Origin.Count > 0)
    {
        context.Response.StatusCode = StatusCodes.Status403Forbidden;
        return;
    }
    if (context.Request.Path != "/healthz")
    {
        var header = context.Request.Headers.Authorization.ToString();
        var sent = header.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) ? Encoding.UTF8.GetBytes(header[7..].Trim()) : [];
        var user = tokens.FirstOrDefault(known => CryptographicOperations.FixedTimeEquals(known.Token, sent)).User;
        if (user is null)
        {
            context.Response.Headers.WWWAuthenticate = "Bearer";
            context.Response.StatusCode = StatusCodes.Status401Unauthorized;
            return;
        }
        context.Items["user"] = user;
    }
    await next();
    // ASP.NET Core answers 400 for a body that does not fit Input.
    if (context.Response is { StatusCode: StatusCodes.Status400BadRequest, HasStarted: false }) context.Response.StatusCode = StatusCodes.Status422UnprocessableEntity;
});

app.MapGet("/healthz", () => "ok");

app.MapPost("/notes", async (Input input, HttpContext context) =>
{
    var text = input.Text?.Trim() ?? "";
    if (text == "" || text.EnumerateRunes().Count() > 200 || text.Contains('\0')) return Results.UnprocessableEntity();
    await using var command = db.CreateCommand("INSERT INTO notes(owner, text) VALUES($1, $2) RETURNING id, text");
    command.Parameters.Add(new NpgsqlParameter<string> { TypedValue = (string)context.Items["user"]! });
    command.Parameters.Add(new NpgsqlParameter<string> { TypedValue = text });
    return Results.Created((string?)null, await One(command));
});

app.MapGet("/notes/{id:long}", async (long id, HttpContext context) =>
{
    await using var command = db.CreateCommand("SELECT id, text FROM notes WHERE id = $1 AND owner = $2");
    command.Parameters.Add(new NpgsqlParameter<long> { TypedValue = id });
    command.Parameters.Add(new NpgsqlParameter<string> { TypedValue = (string)context.Items["user"]! });
    return await One(command) is { } note ? Results.Ok(note) : Results.NotFound();
});

app.Run();

static async Task<Note?> One(NpgsqlCommand command)
{
    await using var rows = await command.ExecuteReaderAsync();
    return await rows.ReadAsync() ? new Note(rows.GetInt64(0), rows.GetString(1)) : null;
}

record Note(long Id, string Text);

record Input(string? Text);

[JsonSourceGenerationOptions(System.Text.Json.JsonSerializerDefaults.Web)]
[JsonSerializable(typeof(Note))]
[JsonSerializable(typeof(Input))]
partial class Json : JsonSerializerContext;
