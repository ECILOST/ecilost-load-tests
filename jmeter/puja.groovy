import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.time.Duration
import java.util.concurrent.ThreadLocalRandom

vars.put('bidReceipt', '')
vars.put('bidMs', '')
def parser = new JsonSlurper()
def fixture = vars.getObject('fixture')
if (fixture == null) {
    def dataDir = new File(props.getProperty('dataDir'))
    def run = parser.parse(new File(dataDir, 'run.json'))
    assert run.scenario == 'jmeter'
    def tokens = parser.parse(new File(dataDir, 'tokens.json'))
    def studentId = run.students[ctx.getThreadNum()]
    fixture = [
        roomId: run.rooms.find { studentId in it.students }.roomId,
        token: tokens.students.find { it.id == studentId }.token,
        client: HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build()
    ]
    vars.putObject('fixture', fixture)
}

def request = { String endpoint ->
    HttpRequest.newBuilder(URI.create('http://127.0.0.1:3003' + endpoint))
        .header('Authorization', 'Bearer ' + fixture.token)
        .timeout(Duration.ofSeconds(10))
}
def state = fixture.client.send(
    request('/rooms/' + fixture.roomId + '/state').GET().build(),
    HttpResponse.BodyHandlers.ofString()
)
SampleResult.setSampleLabel('Consulta de sala')
SampleResult.setResponseCode(state.statusCode().toString())
SampleResult.setSuccessful(state.statusCode() == 200)
if (state.statusCode() != 200) {
    SampleResult.setResponseMessage('Consulta sin respuesta 200')
    return
}

def round = parser.parseText(state.body()).currentRound
if (round == null || round.status != 'ACTIVE') {
    SampleResult.setResponseMessage('Sin ronda activa')
    return
}

long amount = new BigDecimal(round.currentPrice.toString()).longValueExact() +
    ThreadLocalRandom.current().nextInt(100, 500)
def post = request('/rounds/' + round.id + '/bids')
    .header('Content-Type', 'application/json')
    .POST(HttpRequest.BodyPublishers.ofString(JsonOutput.toJson([amount: amount])))
    .build()
SampleResult.setSampleLabel('Puja manual')
long started = System.nanoTime()
def bid = fixture.client.send(post, HttpResponse.BodyHandlers.ofString())
vars.put('bidMs', Long.toString((System.nanoTime() - started).intdiv(1_000_000)))
int code = bid.statusCode()
def receipt = code == 201 ? parser.parseText(bid.body()) : null
boolean accepted = code == 201 && receipt.id && receipt.roundId == round.id &&
    receipt.sequence?.toString()?.isInteger()
SampleResult.setResponseCode(code.toString())
SampleResult.setSuccessful(accepted || code == 409)
SampleResult.setResponseMessage(accepted ? 'Confirmada' :
    (code == 409 ? 'Conflicto de negocio' : 'Respuesta inesperada o recibo inválido'))
if (accepted) vars.put('bidReceipt', receipt.id.toString())
