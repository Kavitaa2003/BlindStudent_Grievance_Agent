"""Measure pure fallback intent selection; never imply actual LLM performance."""
import argparse,json,time
from pathlib import Path
from app.agent.fallback_router import route

def benchmark(path):
    rows=json.loads(Path(path).read_text(encoding="utf-8"))
    details=[]
    for x in rows:
        start=time.perf_counter()
        p=route(x["utterance"])
        ms=(time.perf_counter()-start)*1000
        act=p["action"] if p else None
        details.append({**x,"predicted_action":act,"correct":act==x["expected_action"],"latency_ms":round(ms,4)})
    answered=[x for x in details if x["expected_action"] is not None]
    unknown=[x for x in details if x["expected_action"] is None]
    return {"mode":"deterministic_fallback_only","cases":len(rows),"accuracy":sum(x["correct"] for x in details)/len(rows),
            "known_intent_accuracy":sum(x["correct"] for x in answered)/len(answered),
            "unknown_abstention_rate":sum(x["correct"] for x in unknown)/len(unknown),
            "mean_latency_ms":sum(x["latency_ms"] for x in details)/len(details),"details":details}
def main():
    root=Path(__file__).resolve().parent
    p=argparse.ArgumentParser();p.add_argument("--dataset",default=root/"intents.json");p.add_argument("--output",default=root/"baseline.json")
    a=p.parse_args();report=benchmark(a.dataset);Path(a.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print({k:v for k,v in report.items() if k!="details"})
if __name__=="__main__":main()
