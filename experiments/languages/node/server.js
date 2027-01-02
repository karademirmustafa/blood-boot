// The API of template-postgres with Fastify and pg: notes that belong to the caller.
import cluster from 'node:cluster'
import { timingSafeEqual } from 'node:crypto'
import Fastify from 'fastify'
import pg from 'pg'

const workers = Number(process.env.WORKERS ?? 1)
const users = process.env.API_TOKENS.split(',').map((entry) => entry.split('='))
  .map(([user, token]) => ({ user, token: Buffer.from(token) }))

// PostgreSQL's bigint arrives as text, because it can be larger than a number in JavaScript.
pg.types.setTypeParser(pg.types.builtins.INT8, Number)

const note = { type: 'object', properties: { id: { type: 'integer' }, text: { type: 'string' } } }
const body = { type: 'object', required: ['text'], properties: { text: { type: 'string' } } }

function serve () {
  const db = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: Math.ceil(10 / workers) })
  const app = Fastify({ logger: true, ajv: { customOptions: { coerceTypes: false } } })
  app.decorateRequest('user', null)

  // Runs before anything reads the body.
  app.addHook('onRequest', async (request, reply) => {
    if (request.headers.origin) return reply.code(403).send()
    if (request.url === '/healthz') return
    const [scheme, token = ''] = (request.headers.authorization ?? '').split(' ')
    const sent = Buffer.from(token)
    const caller = scheme.toLowerCase() === 'bearer' &&
      users.find(({ token }) => token.length === sent.length && timingSafeEqual(token, sent))
    if (!caller) return reply.code(401).header('WWW-Authenticate', 'Bearer').send()
    request.user = caller.user
  })

  app.setErrorHandler((error, request, reply) => {
    if (error.statusCode === 400) return reply.code(422).send()
    throw error
  })

  app.get('/healthz', async () => 'ok')

  app.post('/notes', { schema: { body, response: { 201: note } } }, async (request, reply) => {
    const text = request.body.text.trim()
    if (!text || [...text].length > 200 || text.includes('\0')) return reply.code(422).send()
    const { rows } = await db.query({
      name: 'create',
      text: 'INSERT INTO notes(owner, text) VALUES($1, $2) RETURNING id, text',
      values: [request.user, text]
    })
    return reply.code(201).send(rows[0])
  })

  app.get('/notes/:id(^\\d+$)', { schema: { response: { 200: note } } }, async (request, reply) => {
    const { rows } = await db.query({
      name: 'read',
      text: 'SELECT id, text FROM notes WHERE id = $1 AND owner = $2',
      values: [request.params.id, request.user]
    })
    return rows[0] ?? reply.code(404).send()
  })

  app.listen({ host: '127.0.0.1', port: Number(process.env.PORT) })
}

if (workers > 1 && cluster.isPrimary) {
  for (let i = 0; i < workers; i++) cluster.fork()
} else {
  serve()
}
