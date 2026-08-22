# 外部 API 配置说明

项目中的天气、IP 城市定位和当前月份已改为实时接口；演示用户 ID 按配置固定为 `1001`。

## 数据来源

- 天气：[Open-Meteo](https://open-meteo.com/en/docs) 城市检索、天气预报和空气质量接口。
- 用户城市：[IPWhoIs](https://ipwhois.io/documentation)，根据 Streamlit 传入的客户端公网 IP 做城市级近似定位。
- 当前月份：[TimeAPI.io](https://timeapi.io/)，根据浏览器时区获取真实年月；接口不可用时按相同时区的本地时钟降级。
- 用户 ID：读取 `config/agent.yml` 中的 `fixed_user_id`，不调用外部接口。

当前开发配置不需要 API Key。商用部署前应检查各服务的许可、额度和密钥要求。URL、超时、重试次数和固定用户 ID 都可以在 `config/agent.yml` 中调整。

## 运行

项目应使用已有的 `langchain` Conda 环境：

```powershell
& 'D:\anaconda_envs\langchain\python.exe' -m streamlit run app.py
```

## 注意事项

IP 定位只能作为近似结果。部署在反向代理或云平台后，应确认 `st.context.ip_address` 获取的是可信客户端 IP；该值不能用于鉴权或安全判断。若浏览器传来的是局域网/回环地址，程序会让 IPWhoIs 根据服务端出口公网 IP 定位。上线前还应向用户说明 IP 会发送给第三方定位服务，并按适用规则取得同意；免费端点的额度由服务端请求共享。

当前 `data/external/records.csv` 只包含 `2025-01` 至 `2025-12` 的演示数据。真实当前月份已是 `2026-08`，所以“生成本月报告”会正确返回无记录；要生成本月报告，需要在数据源中补充 `2026-08` 数据，或后续把 `fetch_external_data` 也接到业务 API。
