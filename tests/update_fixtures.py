"""离线 HTTP 响应夹具：旧清单字段转换为 Releases API，保留原断言场景。"""
import json
from unittest.mock import Mock


def release_response(body):
    try:
        data = json.loads(body)
        if isinstance(data, dict) and "version" in data:
            data = {"tag_name": "v"+data["version"], "body": data.get("release_notes", ""),
                    "published_at": data.get("update_time", "")+"T00:00:00Z",
                    "assets": [{"name": "DataOmni-Setup.exe", "browser_download_url": data.get("download_url")}],
                    "draft": False, "prerelease": False}
            body = json.dumps(data).encode()
    except (ValueError, TypeError): pass
    result = Mock(status_code=200)
    result.__enter__ = Mock(return_value=result)
    result.__exit__ = Mock(return_value=False)
    result.iter_content.return_value = [body]
    result.raise_for_status.return_value = None
    return result
