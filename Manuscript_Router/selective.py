"""Guard the service shortcut and encode only the residual service description."""
import functools
import re
import local_model as lm

# Fixed application examples, independent of request IDs, endpoints and traffic.
SUPPORT = {
    "Safety": ["poor road visibility", "slow down near roadworks", "sudden lane change",
               "a child has entered the roadway", "a truck lost its cargo", "junction obstruction",
               "risk of impact with another vehicle", "alert motorists to dangerous driving"],
    "Emergency": ["call the police", "a patient needs urgent treatment", "someone needs a doctor",
                  "dispatch a response team", "vehicle on fire", "send help to an injured driver",
                  "life threatening incident", "request rapid medical intervention"],
    "Infotainment": ["passenger wants a cartoon", "play an audiobook", "a television programme",
                      "show the latest football highlights", "connect to a multiplayer match",
                      "watch a film", "online radio for passengers", "share a funny clip"],
    "Telemetry": ["odometer value", "engine performance statistics", "vehicle instrument data",
                  "upload diagnostic codes", "periodic vehicle health measurements", "current location",
                  "state of charge and range", "speedometer and direction samples"],
}

# Dropped only in the embedding input, after the structured parser consumes the full string.
FILLER = set("""send pass please forward message data packets packet route something anything report
from to via through between into from using with without at of for by on the a an and in as or
i need can could you would like want deliver sent relay transmit transfer traffic congestion network
low moderate high light heavy severe medium load is delivery loss pdr delay latency throughput rate
hop hops ber rf vlc only both ground use require required minimum maximum fastest lowest best
some this that it my unknown information communication text payload file update now""".split())


def guard(s, explicit, hits):
    if re.search(r"""["“”'‘’]|\b(?:no|avoid|without|excluding)\s+(?!(?:any |a )?(?:vlc|rf|uavs?|drones?|more than|less than|higher than|lower than)\b)""", s):
        raise ValueError("State one affirmative service and remove quoted or excluded services.")
    if len(explicit) > 1 or len(hits) > 1:
        raise ValueError("Several services detected. State a single service clearly.")


@functools.lru_cache(maxsize=1)
def bank():
    encode, _ = lm.load()
    labels = list(lm.EXAMPLES)
    texts = sum([lm.EXAMPLES[k] + SUPPORT[k] for k in labels], [])
    return encode, labels, encode(texts)


def resolve(s, hits, explicit, phrases, enabled):
    if hits:
        return hits, ("Direct service" if explicit else "Service keywords"), None
    if not enabled:
        raise ValueError("Specify a service or enable MiniLM.")
    for phrase in phrases.values():
        s = s.replace(phrase.lower(), ' ')
    words = re.findall(r"\b[a-z]+\b", s)
    query = " ".join(w for w in words if w not in FILLER)
    if not query or len(query.split()) > 60:
        raise ValueError("Specify a single application, such as braking alerts or engine readings.")
    with lm.lock:
        encode, labels, refs = bank()
        scores = (refs @ encode([query])[0]).reshape(len(labels), -1)
        # Local support with a small consensus term. No forced assignment.
        nearest = scores.topk(3, dim=1).values
        rank = .75 * nearest[:, 0] + .25 * nearest.mean(dim=1)
        values, indices = rank.topk(2)
        i = int(indices[0])
        score = float(nearest[i, 0])
        gap = float(values[0] - values[1])
    if score < .33 or gap < .025:
        raise ValueError("Which service do you need? Specify Safety, Emergency, Infotainment or Telemetry.")
    return [labels[i]], "MiniLM · service phrase", dict(
        name=lm.MODEL, revision=lm.REVISION, prediction=labels[i], fallback=False,
        cosine_similarity=round(score, 4), margin=round(gap, 4))
