import streamlit as st
from agent.react_agent import AgentContext, ReactAgent
import time

#标题
st.title("地扫扫智能客服")
st.divider()


if "agent" not in st.session_state:
    st.session_state["agent"] = ReactAgent()

if "message" not in st.session_state:
    st.session_state["message"] = []

for msg in st.session_state['message']:
    st.chat_message(msg['role']).write(msg['content'])


    

#用户输入提示词
prompt = st.chat_input("请输入问题", submit_mode="disable")

if prompt:
    st.chat_message("user").write(prompt)
    st.session_state['message'].append({"role": "user", "content": prompt})

    response_messages = []


    with st.spinner("智能客服思考中......"):
        request_context: AgentContext = {}
        if st.context.ip_address:
            request_context["client_ip"] = st.context.ip_address
        if st.context.timezone:
            request_context["timezone"] = st.context.timezone

        res = st.session_state['agent'].execute_stream(
            prompt, context=request_context
        )

        def capture(generator, cache_list):
            for chunk in generator:
                cache_list.append(chunk)
                for char in chunk:
                    time.sleep(0.01)
                    yield char

        st.chat_message("assistant").write_stream(capture(res, response_messages))

        if response_messages:
            final_response = response_messages[-1]
        else:
            final_response = "抱歉，本次未生成有效回复，请稍后重试。"
            st.chat_message("assistant").write(final_response)

        st.session_state["message"].append(
            {"role": "assistant", "content": final_response}
        )
        st.rerun()

