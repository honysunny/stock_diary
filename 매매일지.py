import streamlit as st
import pandas as pd
import os
from datetime import datetime
import FinanceDataReader as fdr

# --- 페이지 설정 ---
st.set_page_config(page_title="완벽한 포트폴리오 일지", layout="wide")
FILE_PATH = 'trading_journal.csv'

# --- 초기화 로직 ---
if 'reset_trigger' not in st.session_state:
    st.session_state['reset_trigger'] = False

if st.session_state['reset_trigger']:
    # 🔥 초기화 목록에 합병 관련 키 추가
    keys_to_clear = ['k_stock_manual', 'k_stock_select', 'k_price', 'k_qty', 'k_avg_buy', 'k_manual_profit', 'k_lesson', 
                     'k_old_stock', 'k_old_price', 'k_new_stock', 'k_new_qty', 'k_new_price', 'k_new_total_manual', 'k_use_custom_total']
    for key in keys_to_clear:
        if key in st.session_state:
            if 'qty' in key:
                st.session_state[key] = 1
            elif 'select' in key or 'stock' in key:
                st.session_state[key] = None
            elif 'price' in key or 'avg' in key or 'profit' in key or 'total' in key:
                st.session_state[key] = 0
            elif 'use_custom' in key:
                st.session_state[key] = False
            else:
                st.session_state[key] = ""
    st.session_state['reset_trigger'] = False

if 'confirm_delete' not in st.session_state:
    st.session_state['confirm_delete'] = False

if 'last_selected_stock' not in st.session_state:
    st.session_state['last_selected_stock'] = None

# --- 1. 종목 리스트 ---
@st.cache_data
def get_stock_list():
    df_krx = fdr.StockListing('KRX')
    krx_list = df_krx['Name'].tolist()
    df_sp500 = fdr.StockListing('S&P500')
    sp500_list = df_sp500['Name'].tolist()
    return sorted(krx_list + sp500_list)

# --- 2. 데이터 관리 ---
def load_data():
    if not os.path.exists(FILE_PATH):
        return pd.DataFrame(columns=[
            "날짜", "종목명", "구분", "단가", "수량", "총액", 
            "매수평단", "수수료", "손익금", "수익률", "배운점"
        ])
    df = pd.read_csv(FILE_PATH)
    if not df.empty and '날짜' in df.columns:
        df['날짜'] = pd.to_datetime(df['날짜'])
    
    expected_cols = ["매수평단", "수수료", "손익금", "수익률"]
    for col in expected_cols:
        if col not in df.columns:
            df[col] = 0
    return df

def save_new_entry(date, name, type_, price, qty, total, avg_buy_price, fee, profit_amt, profit_rate, lesson):
    new_data = pd.DataFrame({
        "날짜": [pd.to_datetime(date)],
        "종목명": [name],
        "구분": [type_],
        "단가": [price],
        "수량": [qty],
        "총액": [total],
        "매수평단": [avg_buy_price],
        "수수료": [fee],
        "손익금": [profit_amt],
        "수익률": [profit_rate],
        "배운점": [lesson]
    })
    current_df = load_data()
    updated_df = pd.concat([current_df, new_data], ignore_index=True)
    updated_df.to_csv(FILE_PATH, index=False)
    return updated_df

def recalculate_dataframe(df):
    for index, row in df.iterrows():
        df.at[index, '총액'] = row['단가'] * row['수량']
        if "매도" in row['구분']:
            sell_total = row['단가'] * row['수량']
            fee = row['수수료']
            if row['매수평단'] > 0:
                buy_total = row['매수평단'] * row['수량']
                profit = sell_total - buy_total - fee
                rate = (profit / buy_total) * 100 if buy_total > 0 else 0
                df.at[index, '손익금'] = profit
                df.at[index, '수익률'] = rate
            else:
                pass 
    return df

def get_portfolio_summary(df):
    if df.empty:
        return {}
    portfolio = {}
    grouped = df.groupby('종목명')
    for name, group in grouped:
        total_buy_qty = 0
        real_buy_amount_sum = 0 
        total_sell_qty = 0
        for _, row in group.iterrows():
            if "매수" in row['구분']:
                total_buy_qty += row['수량']
                real_buy_amount_sum += row['총액'] 
            elif "매도" in row['구분']:
                total_sell_qty += row['수량']
        current_qty = total_buy_qty - total_sell_qty
        avg_price = int(real_buy_amount_sum / total_buy_qty) if total_buy_qty > 0 else 0
        if current_qty > 0:
            if total_buy_qty > 0:
                current_total_buy_amt = real_buy_amount_sum * (current_qty / total_buy_qty)
            else:
                current_total_buy_amt = 0
            portfolio[name] = {
                "qty": current_qty,
                "avg_price": avg_price,
                "total_amt": int(current_total_buy_amt)
            }
    return portfolio

# --- 화면 구성 ---
st.title("⚡ 실시간 반응형 주식 일지")
st.markdown("---")

with st.spinner('종목 로딩 중...'):
    stock_list = get_stock_list()

df = load_data()
portfolio_data = get_portfolio_summary(df)

col1, col2 = st.columns([1, 2])

# [왼쪽] 입력 섹션
with col1:
    st.subheader("📝 거래 기록")
    
    trade_type = st.radio("어떤 거래인가요?", ["🔴 매수", "🔵 매도", "🔄 합병/교환 (종목변경)"], horizontal=True)
    date = st.date_input("날짜", datetime.now())

    # ---------------------------------------------------------
    # Case A: 일반 매수/매도
    # ---------------------------------------------------------
    if "합병" not in trade_type:
        use_manual_input = st.checkbox("직접 입력 (리스트에 없음)")
        
        selected_stock = None
        if use_manual_input:
            stock_name = st.text_input("종목명 직접 입력", key="k_stock_manual")
            if stock_name: selected_stock = stock_name
        else:
            stock_name = st.selectbox("종목 검색", stock_list, index=None, placeholder="종목명 입력", key="k_stock_select")
            selected_stock = stock_name

        current_my_avg = 0
        if selected_stock:
            if selected_stock in portfolio_data:
                info = portfolio_data[selected_stock]
                current_my_avg = info['avg_price']
                st.info(f"💡 [보유 중] {selected_stock} : {info['qty']}주 / 평단 {info['avg_price']:,}원")
            elif "매도" in trade_type:
                st.warning("⚠️ 기록상 보유하지 않은 종목입니다.")

            if st.session_state['last_selected_stock'] != selected_stock:
                st.session_state['last_selected_stock'] = selected_stock 
                if 'k_avg_buy' in st.session_state:
                    st.session_state['k_avg_buy'] = current_my_avg if current_my_avg > 0 else 0
        else:
            st.session_state['last_selected_stock'] = None

        c1, c2 = st.columns(2)
        with c1: price = st.number_input("단가 (체결가)", min_value=0, step=100, key="k_price")
        with c2: qty = st.number_input("수량", min_value=1, step=1, key="k_qty")

        avg_buy_price = 0
        fee_rate = 0.2
        profit_input_mode = "평단가 입력" 
        manual_profit = 0

        if "매도" in trade_type:
            st.markdown("---")
            profit_input_mode = st.radio("입력 방식", ["📊 평단가 기준", "💰 수익금 기준"])
            
            if profit_input_mode == "📊 평단가 기준":
                c3, c4 = st.columns(2)
                with c3: avg_buy_price = st.number_input("내 매수 평단", min_value=0, step=100, key="k_avg_buy")
                with c4: fee_rate = st.number_input("수수료율(%)", min_value=0.0, value=0.2, step=0.01, format="%.2f")
            else:
                st.success("최종 수익금을 입력하세요.")
                c3, c4 = st.columns(2)
                with c3: manual_profit = st.number_input("실현 손익금 (원)", step=1000, key="k_manual_profit")
                with c4: fee_rate = st.number_input("수수료율(%)", min_value=0.0, value=0.2, step=0.01, format="%.2f")

        lesson = st.text_area("비고 / 배운 점", height=100, key="k_lesson")
        
        if st.button("💾 저장하기", type="primary", use_container_width=True):
            if not stock_name:
                st.error("종목명을 입력해주세요!")
            else:
                total_amount = price * qty
                profit_loss_amount = 0
                profit_loss_rate = 0.0
                fee_amount = 0
                
                if "매도" in trade_type:
                    sell_total = price * qty
                    fee_amount = int(sell_total * (fee_rate / 100))

                    if profit_input_mode == "📊 평단가 기준":
                        if avg_buy_price > 0:
                            buy_total = avg_buy_price * qty
                            profit_loss_amount = sell_total - buy_total - fee_amount
                            profit_loss_rate = (profit_loss_amount / buy_total) * 100
                    else:
                        profit_loss_amount = manual_profit 
                        buy_total = sell_total - fee_amount - profit_loss_amount
                        if qty > 0: avg_buy_price = int(buy_total / qty)
                        if buy_total > 0: profit_loss_rate = (profit_loss_amount / buy_total) * 100
                    save_avg = avg_buy_price
                else:
                    save_avg = price if "매수" in trade_type else 0

                save_new_entry(date, stock_name, trade_type, price, qty, total_amount, save_avg, fee_amount, profit_loss_amount, profit_loss_rate, lesson)
                st.session_state['reset_trigger'] = True 
                st.toast(f"✅ [{stock_name}] 저장 완료!")
                st.rerun()

    # ---------------------------------------------------------
    # Case B: 합병/교환 (🔥 총액 수정 기능 추가됨)
    # ---------------------------------------------------------
    else:
        st.info("🔄 구 주식을 매도 처리하고, 신규 주식을 매수 처리합니다.")
        
        # 1. 사라지는 주식 (Old)
        st.markdown("#### 1. 사라지는 주식 (Old)")
        my_stocks = list(portfolio_data.keys()) if portfolio_data else []
        old_stock = st.selectbox("어떤 종목이 사라지나요?", my_stocks, index=None, placeholder="보유 종목 선택", key="k_old_stock")
        
        old_qty = 0
        old_avg = 0
        if old_stock:
            info = portfolio_data[old_stock]
            old_qty = info['qty']
            old_avg = info['avg_price']
            st.caption(f"보유 수량: {old_qty}주 / 평단: {old_avg:,}원")
        
        old_price = st.number_input("합병(청산) 확정가 (1주당)", min_value=0, step=100, key="k_old_price")
        
        st.markdown("---")
        
        # 2. 새로 받는 주식 (New)
        st.markdown("#### 2. 새로 받는 주식 (New)")
        new_stock = st.selectbox("어떤 종목을 받나요?", stock_list, index=None, placeholder="신규 종목 검색", key="k_new_stock")
        
        c_n1, c_n2 = st.columns(2)
        with c_n1: new_qty = st.number_input("신규 수량", min_value=1, step=1, key="k_new_qty")
        with c_n2: new_price = st.number_input("신규 평단가 (1주당)", min_value=0, step=100, key="k_new_price")
        
        # 🔥 [핵심 추가] 총액 수정 기능
        auto_calc_total = int(new_qty * new_price)
        st.caption(f"🧮 자동 계산 총액: {auto_calc_total:,}원")
        
        use_custom_total = st.checkbox("총액 직접 수정 (원단위 보정)", key="k_use_custom_total")
        
        final_new_total = auto_calc_total
        if use_custom_total:
            final_new_total = st.number_input("확정 총액 (원)", value=auto_calc_total, step=1, key="k_new_total_manual")
        
        merger_note = st.text_area("합병 메모", value="합병/스왑으로 인한 자동 매매 기록", height=60)
        
        if st.button("🔄 합병 실행 (자동 매도+매수)", type="primary", use_container_width=True):
            if not old_stock or not new_stock:
                st.error("종목을 선택해주세요.")
            else:
                # 1. 구 주식 매도
                sell_total = old_price * old_qty
                buy_total = old_avg * old_qty
                profit = sell_total - buy_total
                rate = (profit / buy_total) * 100 if buy_total > 0 else 0
                
                save_new_entry(date, old_stock, "🔵 매도 (합병청산)", old_price, old_qty, sell_total, old_avg, 0, profit, rate, merger_note)
                
                # 2. 신규 주식 매수 (🔥 수정된 총액 반영)
                save_new_entry(date, new_stock, "🔴 매수 (합병신규)", new_price, new_qty, final_new_total, 0, 0, 0, 0, merger_note)
                
                st.session_state['reset_trigger'] = True
                st.toast(f"✅ [{old_stock}] -> [{new_stock}] 교환 완료! (총액: {final_new_total:,}원)")
                st.rerun()

# [오른쪽] 탭 뷰
with col2:
    tab1, tab2, tab3, tab4 = st.tabs(["💼 보유 잔고", "💰 매도 실현 손익", "📖 매수 시나리오", "🛠️ 전체 수정/삭제"])

    with tab1:
        st.caption("👇 '확인' 체크: 상세내역")
        if portfolio_data:
            p_list = []
            total_eval = 0
            for name, info in portfolio_data.items():
                eval_amt = info['total_amt'] 
                total_eval += eval_amt
                p_list.append({
                    "종목명": name,
                    "보유수량": info['qty'],
                    "추정평단": info['avg_price'],
                    "매수총액": eval_amt 
                })
            p_df = pd.DataFrame(p_list)
            
            p_df.insert(0, "확인", False)
            
            edited_p_df = st.data_editor(
                p_df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "확인": st.column_config.CheckboxColumn(width="small"),
                    "보유수량": st.column_config.NumberColumn(format="%d주"),
                    "추정평단": st.column_config.NumberColumn(format="%d원"),
                    "매수총액": st.column_config.NumberColumn(format="%d원"),
                },
                disabled=["종목명", "보유수량", "추정평단", "매수총액"]
            )
            st.metric("총 매수 평가 금액", f"{total_eval:,.0f}원")
            
            checked_rows = edited_p_df[edited_p_df["확인"] == True]
            if not checked_rows.empty:
                selected_stock_name = checked_rows.iloc[0]['종목명']
                st.markdown("---")
                st.subheader(f"📂 [{selected_stock_name}] 매수 히스토리")
                history_df = df[(df['종목명'] == selected_stock_name) & (df['구분'].str.contains("매수"))].copy()
                if not history_df.empty:
                    history_df = history_df.sort_values(by="날짜", ascending=False)
                    st.dataframe(history_df, use_container_width=True, hide_index=True, column_config={"날짜": st.column_config.DateColumn(format="YYYY-MM-DD"), "단가": st.column_config.NumberColumn(format="%d원"), "수량": st.column_config.NumberColumn(format="%d주"), "총액": st.column_config.NumberColumn(format="%d원"), "배운점": st.column_config.TextColumn(width="medium")})
                else:
                    st.info("매수 기록이 없습니다.")
        else:
            st.info("현재 보유 중인 종목이 없습니다.")

    with tab2:
        sell_df = df[df['구분'].str.contains("매도")]
        if not sell_df.empty:
            sell_df['연월'] = sell_df['날짜'].dt.strftime('%Y-%m')
            monthly_profit = sell_df.groupby('연월')['손익금'].sum().sort_index(ascending=False)
            mc1, mc2 = st.columns([2, 1])
            with mc1: st.bar_chart(monthly_profit, color="#FF4B4B")
            with mc2: st.dataframe(monthly_profit, use_container_width=True, column_config={"손익금": st.column_config.NumberColumn(format="%d원")})
            total_profit = sell_df['손익금'].sum()
            color = "red" if total_profit > 0 else "blue"
            st.markdown(f"### 💸 총 실현 손익: <span style='color:{color}'>{total_profit:,.0f}원</span>", unsafe_allow_html=True)
            st.dataframe(sell_df.sort_values(by="날짜", ascending=False), use_container_width=True, hide_index=True, column_config={"날짜": st.column_config.DateColumn(format="YYYY-MM-DD"), "손익금": st.column_config.NumberColumn(format="%d원"), "수익률": st.column_config.NumberColumn(format="%.2f%%")})
        else:
            st.info("매도 내역이 없습니다.")

    with tab3:
        buy_df = df[df['구분'].str.contains("매수")]
        if not buy_df.empty:
            buy_df = buy_df.sort_values(by="날짜", ascending=False)
            for index, row in buy_df.iterrows():
                with st.expander(f"[{row['날짜'].strftime('%y-%m-%d')}] {row['종목명']} ({row['단가']:,}원 / {row['수량']}주)"):
                    st.write(row['배운점'] if row['배운점'] else "(내용 없음)")
        else:
            st.info("매수 내역이 없습니다.")

    with tab4:
        st.warning("⚠️ '손익금'을 직접 수정해도 저장되며, '단가/수량'을 수정하면 손익금이 자동 재계산됩니다.")
        if not df.empty:
            df = df.sort_values(by="날짜", ascending=False)
            df_edit = df.copy()
            df_edit.insert(0, "삭제", False)
            edited_df = st.data_editor(df_edit, use_container_width=True, hide_index=True, column_config={"삭제": st.column_config.CheckboxColumn(width="small"), "날짜": st.column_config.DateColumn(format="YYYY-MM-DD"), "단가": st.column_config.NumberColumn(format="%d원"), "매수평단": st.column_config.NumberColumn(format="%d원"), "손익금": st.column_config.NumberColumn(format="%d원")}, disabled=["수익률"])
            c_save, c_del = st.columns([1, 1])
            with c_save:
                if st.button("💾 수정사항 저장"):
                    df_to_save = edited_df.drop(columns=["삭제"])
                    df_recalculated = recalculate_dataframe(df_to_save)
                    df_recalculated.to_csv(FILE_PATH, index=False)
                    st.toast("✅ 수정사항이 저장되었습니다!")
                    st.rerun()
            with c_del:
                if st.button("🗑️ 선택 삭제"):
                    to_delete = edited_df[edited_df["삭제"] == True]
                    if not to_delete.empty:
                        st.session_state['confirm_delete'] = True
                    else:
                        st.warning("항목 선택 필요")
            if st.session_state['confirm_delete']:
                st.error("정말 삭제하시겠습니까?")
                if st.button("✅ 네, 삭제"):
                    df_remaining = edited_df[edited_df["삭제"] == False].drop(columns=["삭제"])
                    df_recalculated = recalculate_dataframe(df_remaining)
                    df_recalculated.to_csv(FILE_PATH, index=False)
                    st.session_state['confirm_delete'] = False
                    st.toast("🗑️ 삭제되었습니다.")
                    st.rerun()
                if st.button("취소"):
                    st.session_state['confirm_delete'] = False
                    st.rerun()