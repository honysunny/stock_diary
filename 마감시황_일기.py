import streamlit as st
import pandas as pd
import os
from datetime import datetime

# --- 페이지 설정 ---
st.set_page_config(page_title="마감시황 세줄 요약", layout="wide")
FILE_PATH = 'market_diary.csv'

# --- 초기화 로직 (입력창 비우기용) ---
if 'clear_diary' not in st.session_state:
    st.session_state['clear_diary'] = False

if st.session_state['clear_diary']:
    st.session_state['d_content'] = ""
    st.session_state['clear_diary'] = False

# --- 데이터 관리 함수 ---
def load_diary():
    if not os.path.exists(FILE_PATH):
        return pd.DataFrame(columns=["날짜", "내용"])
    df = pd.read_csv(FILE_PATH)
    if not df.empty and '날짜' in df.columns:
        df['날짜'] = pd.to_datetime(df['날짜'])
    return df

def save_diary(date, content):
    new_data = pd.DataFrame({
        "날짜": [pd.to_datetime(date)],
        "내용": [content]
    })
    current_df = load_diary()
    updated_df = pd.concat([current_df, new_data], ignore_index=True)
    updated_df.to_csv(FILE_PATH, index=False)
    return updated_df

# --- 화면 구성 ---
st.title("📢 오늘의 마감시황 (세 줄 요약)")
st.caption("신한투자증권 마감시황을 읽고 핵심 내용을 세 줄로 정리해보세요.")
st.markdown("---")

col1, col2 = st.columns([1, 1])

# [왼쪽] 작성하기
with col1:
    st.subheader("🖊️ 작성하기")
    
    with st.form("diary_form", clear_on_submit=False):
        date = st.date_input("날짜", datetime.now())
        content = st.text_area(
            "오늘의 핵심 요약 (3줄)", 
            height=150, 
            placeholder="1. 오늘 코스피는 외인 매수로 상승 마감.\n2. 반도체 섹터가 강세였음.\n3. 내일은 CPI 발표 주의.",
            key="d_content"
        )
        
        submitted = st.form_submit_button("💾 저장하기", type="primary", use_container_width=True)
        
        if submitted:
            if not content:
                st.error("내용을 입력해주세요!")
            else:
                save_diary(date, content)
                st.session_state['clear_diary'] = True # 초기화 트리거
                st.toast("✅ 오늘 공부 완료!")
                st.rerun()

# [오른쪽] 지난 기록 모아보기
with col2:
    st.subheader("📚 지난 기록")
    df = load_diary()
    
    if not df.empty:
        # 최신순 정렬
        df = df.sort_values(by="날짜", ascending=False)
        
        # 탭으로 보기/수정 분리
        tab_view, tab_edit = st.tabs(["👀 보기", "🛠️ 수정/삭제"])
        
        # 1. 보기 탭 (카드 형태)
        with tab_view:
            for index, row in df.iterrows():
                with st.chat_message("assistant"): # 말풍선 스타일로 깔끔하게
                    st.write(f"**{row['날짜'].strftime('%Y-%m-%d')}**")
                    st.text(row['내용'])
        
        # 2. 수정/삭제 탭 (데이터 에디터)
        with tab_edit:
            df_edit = df.copy()
            df_edit.insert(0, "삭제", False)
            
            edited_df = st.data_editor(
                df_edit,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "삭제": st.column_config.CheckboxColumn(width="small"),
                    "날짜": st.column_config.DateColumn(format="YYYY-MM-DD"),
                    "내용": st.column_config.TextColumn(width="large"),
                }
            )
            
            if st.button("🗑️ 삭제 및 수정 적용"):
                # 삭제 체크된 것 제외
                to_save = edited_df[edited_df["삭제"] == False].drop(columns=["삭제"])
                to_save.to_csv(FILE_PATH, index=False)
                st.success("반영되었습니다.")
                st.rerun()
                
    else:
        st.info("아직 작성된 시황 일기가 없습니다.")