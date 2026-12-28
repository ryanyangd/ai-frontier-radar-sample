"""Write one daily page. Safe to run again: an existing day is left alone.

This public copy only ever holds clearly labelled sample content.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
MS = "https://learn.microsoft.com/en-us/azure/"
LINKS = {
    "gateway": ("AI gateway capabilities in Azure API Management", "Azure API 管理中的 AI 网关功能", MS + "api-management/genai-gateway-capabilities"),
    "gwguide": ("Access language models through a gateway", "通过网关访问语言模型", MS + "architecture/ai-ml/guide/azure-openai-gateway-guide"),
    "multi": ("Use a gateway in front of several model deployments", "在多个模型部署之前使用网关", MS + "architecture/ai-ml/guide/azure-openai-gateway-multi-backend"),
    "tokens": ("Token limit policy reference", "令牌限制策略参考", MS + "api-management/llm-token-limit-policy"),
    "auth": ("Authenticate and authorise access to LLM APIs", "对 LLM API 的访问进行身份验证和授权", MS + "api-management/api-management-authenticate-authorize-ai-apis"),
    "apimwaf": ("Well-Architected guide to API Management", "API 管理的架构良好指南", MS + "well-architected/service-guides/azure-api-management"),
    "appdesign": ("Application design for AI workloads", "AI 工作负载的应用设计", MS + "well-architected/ai/application-design"),
    "ready": ("Architecture and governance for AI", "AI 的架构与治理", MS + "cloud-adoption-framework/ai/ready"),
    "swaauth": ("Authenticate and authorise Static Web Apps", "Static Web Apps 的身份验证和授权", MS + "static-web-apps/authentication-authorization"),
    "swaconfig": ("Configure Azure Static Web Apps", "配置 Azure Static Web Apps", MS + "static-web-apps/configuration"),
}


def sydney_today(now: dt.datetime | None = None) -> dt.date:
    return (now or dt.datetime.now(dt.timezone.utc)).astimezone(ZoneInfo("Australia/Sydney")).date()


def write_sample(day: dt.date, folder: Path = ROOT / "data/sample") -> bool:
    path = folder / f"{day}.json"
    if path.exists():
        return False
    samples = json.loads((Path(__file__).parent / "samples.json").read_text(encoding="utf-8"))
    pick = dict(samples[day.toordinal() % len(samples)])
    pick["links"] = [dict(zip(("title", "title_zh", "url"), LINKS[k])) for k in pick["links"]]
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"date": str(day), "sample": True, **pick}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--date", type=dt.date.fromisoformat, default=None, help="defaults to today in Sydney")
    day = p.parse_args().date or sydney_today()
    print(f"{day}: {'written' if write_sample(day) else 'already there, nothing to do'}")
