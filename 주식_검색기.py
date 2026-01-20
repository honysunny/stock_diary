import streamlit as st
import FinanceDataReader as fdr
import pandas as pd

# 1. 페이지 설정
st.set_page_config(page_title="주식 검색기", layout="wide")
st.title("⚡ ")

# -----------------------------------------------------------
# 데이터 가져오기
# -----------------------------------------------------------
@st.cache_data
def get_safe_data():
    df = fdr.StockListing('KRX')
    return df

with st.spinner('데이터 로딩 중...'):
    try:
        df = get_safe_data()
    except:
        df = pd.DataFrame()

# 2. 데이터 청소
if not df.empty:
    target_cols = ['Close', 'Marcap', 'Stocks']
    for col in target_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col].astype(str).str.replace(',', ''), errors='coerce').fillna(0)
    
    if 'Dept' not in df.columns:
        df['Dept'] = '기타'

# 3. 사이드바 (여기서 Form을 씁니다!)
st.sidebar.header("🔍 검색 옵션")

if not df.empty:
    # [핵심] st.form으로 감싸면 '엔터'가 먹힙니다!
    with st.sidebar.form(key='search_form'):
        
        # (1) 종목명 검색
        st.subheader("1. 종목명 검색")
        # 엔터 치면 이 form이 제출(Submit) 됩니다.
        search_text = st.text_input("종목명 (예: samsung, 코스맥스)", "") 
        st.markdown("---")

        # (2) 시장 & 소속부 필터
        st.subheader("2. 시장 & 소속부")
        market_list = ['전체'] + sorted(df['Market'].unique().tolist())
        market_option = st.selectbox("시장", market_list)
        
        dept_list = ['전체'] + sorted(df['Dept'].fillna('기타').unique().tolist())
        dept_option = st.selectbox("소속부", dept_list)
        st.markdown("---")

        # (3) 시가총액 필터
        st.subheader("3. 시가총액 (단위: 억 원)")
        col1, col2 = st.columns(2)
        min_cap_input = col1.number_input("최소 (억)", value=1000, step=100)
        max_cap_input = col2.number_input("최대 (억)", value=5000000, step=100)
        st.markdown("---")

        # [버튼] 폼 안에 있는 버튼은 '제출(Submit)' 버튼이 됩니다.
        search_btn = st.form_submit_button("검색 시작 (Enter)")

    # 4. 필터링 로직 (버튼 누르거나, 폼 안에서 엔터 치면 실행됨)
    if search_btn or search_text or market_option or dept_option: # 한번이라도 실행되게
        result = df.copy()
        
        # (1) 이름 검색 (대소문자 무시 기능 추가!)
        if search_text:
            # case=False : 대소문자 구분 안 함 (Samsung == samsung)
            result = result[result['Name'].str.contains(search_text, case=False)]

        # (2) 시장 필터
        if market_option != '전체':
            result = result[result['Market'] == market_option]
            
        # (3) 소속부 필터
        if dept_option != '전체':
            result = result[result['Dept'] == dept_option]
            
        # (4) 시가총액 필터
        result = result[
            (result['Marcap'] / 100000000 >= min_cap_input) &
            (result['Marcap'] / 100000000 <= max_cap_input)
        ]
        
        # 정렬
        result = result.sort_values(by='Marcap', ascending=False)
        
        # --- 링크 생성 ---
        result['네이버_URL'] = "https://finance.naver.com/item/main.naver?code=" + result['Code']
        result['FnGuide_URL'] = "http://comp.fnguide.com/SVO2/ASP/SVD_Main.asp?pGB=1&gicode=A" + result['Code']
        result['Marcap_억'] = result['Marcap'] / 100000000
        
        # 결과 화면
        st.success(f"검색 결과: {len(result)}개")
        
        final_cols = ['Code', 'Name', 'Market', 'Close', 'Marcap_억', '네이버_URL', 'FnGuide_URL']
        
        st.dataframe(
            result[final_cols],
            column_config={
                "Close": st.column_config.NumberColumn("현재가", format="%d원"),
                "Marcap_억": st.column_config.NumberColumn("시가총액", format="%d억"),
                "네이버_URL": st.column_config.LinkColumn("시세", display_text="네이버 🟢"),
                "FnGuide_URL": st.column_config.LinkColumn("재무", display_text="FnGuide 📘")
            },
            hide_index=True
        )
        
        if len(result) == 0:
            st.warning("조건에 맞는 종목이 없습니다.")

else:
    st.error("데이터 로딩 실패")