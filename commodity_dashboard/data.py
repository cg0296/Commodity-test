from __future__ import annotations

import os
import hashlib
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


@dataclass(frozen=True)
class Commodity:
    symbol: str
    label: str
    description: str
    group_name: str
    factor: float | None


class WarehouseClient:
    def __init__(self, connection_string: str | None):
        self.connection_string = connection_string
        self._engine: Engine | None = None

    @property
    def is_live(self) -> bool:
        return bool(self.connection_string)

    def engine(self) -> Engine:
        if not self.connection_string:
            raise RuntimeError("DATABASE_URL is not configured")
        if self._engine is None:
            self._engine = create_engine(self.connection_string, pool_pre_ping=True)
        return self._engine

    def query(self, sql: str, params: dict | None = None) -> pd.DataFrame:
        with self.engine().connect() as connection:
            return pd.read_sql_query(text(sql), connection, params=params or {})


class CommodityRepository:
    def __init__(self, client: WarehouseClient):
        self.client = client

    def list_commodities(self) -> pd.DataFrame:
        if not self.client.is_live:
            return demo_commodities()

        sql = """
        SELECT
            Symbol AS symbol,
            COALESCE(SymbolLabel, Symbol) AS label,
            COALESCE(SymbolDescription, Symbol) AS description,
            COALESCE(SymbolGroup, 'Other') AS group_name,
            TRY_CONVERT(float, Factor) AS factor
        FROM dbo.DIM_SYMBOL_MASTER
        WHERE ActiveFlag = 1 OR SOURCE = 'MANUAL'
        ORDER BY COALESCE([Order], 9999), Symbol
        """
        try:
            frame = self.client.query(sql)
            if frame.empty:
                return demo_commodities()
            return frame
        except Exception:
            return demo_commodities()

    def forward_curve(self, symbol: str) -> pd.DataFrame:
        if not self.client.is_live:
            return demo_forward_curve(symbol)

        queries = [
            """
            SELECT TOP 24
                tradingDate AS as_of_date,
                HorizonDate AS contract_date,
                Contract AS contract_code,
                ContractClose AS price,
                perc_rnk AS percentile_rank,
                PERCENTILE_RANK_SIGNAL AS signal_strength
            FROM dbo.VW_FC_CONTRACT_MONTHLY_PBI
            WHERE SYMBOL = :symbol
            ORDER BY tradingDate DESC, HorizonDate ASC
            """,
            """
            SELECT TOP 24
                tradingDate AS as_of_date,
                HorizonDate AS contract_date,
                Contract AS contract_code,
                ContractClose AS price,
                perc_rnk AS percentile_rank,
                PERCENTILE_RANK_SIGNAL AS signal_strength
            FROM dbo.VW_PERCENTILE_RANK_MODEL_ALL
            WHERE SYMBOL = :symbol
            ORDER BY tradingDate DESC, HorizonDate ASC
            """,
            """
            SELECT TOP 24
                [Date] AS as_of_date,
                Month AS contract_date,
                Contract AS contract_code,
                Close AS price,
                NULL AS percentile_rank,
                NULL AS signal_strength
            FROM dbo.VW_CONTRACT_MONTHLY_ALL
            WHERE Symbol = :symbol
            ORDER BY [Date] DESC, Month ASC
            """,
        ]
        for sql in queries:
            try:
                frame = self.client.query(sql, {"symbol": symbol})
                if not frame.empty:
                    return self._finalize_forward_curve(frame)
            except Exception:
                continue
        return demo_forward_curve(symbol)

    def signal_history(self, symbol: str) -> pd.DataFrame:
        if not self.client.is_live:
            return demo_signal_history(symbol)

        queries = [
            """
            SELECT TOP 100
                [Date] AS signal_date,
                BuySignal AS buy_signal,
                currentSignal AS current_signal,
                previousSignal AS previous_signal,
                Close AS close_price
            FROM dbo.FACT_BT_BUY_SIGNALS
            WHERE SYMBOL = :symbol
            ORDER BY [Date] DESC
            """,
            """
            SELECT TOP 100
                BuySignalDate AS signal_date,
                1 AS buy_signal,
                NULL AS current_signal,
                NULL AS previous_signal,
                BuySignalClose AS close_price
            FROM dbo.combinedbuysignals
            WHERE SYMBOL = :symbol
            ORDER BY BuySignalDate DESC
            """,
        ]
        for sql in queries:
            try:
                frame = self.client.query(sql, {"symbol": symbol})
                if not frame.empty:
                    return self._finalize_signal_history(frame)
            except Exception:
                continue
        return demo_signal_history(symbol)

    def trend_history(self, symbol: str) -> pd.DataFrame:
        if not self.client.is_live:
            return demo_trend_history(symbol)

        sql = """
        SELECT TOP 260
            [date] AS trend_date,
            close,
            SHORT_TERM_TREND AS short_term_trend,
            LONG_TERM_TREND AS long_term_trend,
            TOTAL_SCORE AS total_score,
            OVERALL_TREND AS overall_trend,
            EMA3 AS ema_fast,
            EMA10 AS ema_medium,
            EMA26 AS ema_slow
        FROM dbo.VW_TREND_MODEL
        WHERE Symbol = :symbol
        ORDER BY [date] DESC
        """
        try:
            frame = self.client.query(sql, {"symbol": symbol})
            if not frame.empty:
                return self._finalize_trend_history(frame)
        except Exception:
            pass
        return demo_trend_history(symbol)

    def relative_value_history(self, symbol: str) -> pd.DataFrame:
        if not self.client.is_live:
            return demo_relative_value_history(symbol)

        queries = [
            """
            SELECT TOP 260
                tradingDate AS rv_date,
                ContractClose AS contract_close,
                perc_rnk AS percentile_rank,
                PERCENTILE_RANK_SIGNAL AS percentile_signal,
                target
            FROM dbo.VW_PERCENTILE_RANK_MODEL
            WHERE SYMBOL = :symbol
            ORDER BY tradingDate DESC
            """,
            """
            SELECT TOP 260
                tradingDate AS rv_date,
                ContractClose AS contract_close,
                perc_rnk AS percentile_rank,
                PERCENTILE_RANK_SIGNAL AS percentile_signal,
                target
            FROM dbo.VW_PERCENTILE_RANK_MODEL_ALL
            WHERE SYMBOL = :symbol
            ORDER BY tradingDate DESC
            """,
        ]
        for sql in queries:
            try:
                frame = self.client.query(sql, {"symbol": symbol})
                if not frame.empty:
                    return self._finalize_relative_value(frame)
            except Exception:
                continue
        return demo_relative_value_history(symbol)

    @staticmethod
    def _finalize_forward_curve(frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame.copy()
        frame["as_of_date"] = pd.to_datetime(frame["as_of_date"])
        frame["contract_date"] = pd.to_datetime(frame["contract_date"])
        latest = frame["as_of_date"].max()
        frame = frame.loc[frame["as_of_date"] == latest].sort_values("contract_date")
        frame["tenor_months"] = np.arange(1, len(frame) + 1)
        return frame.reset_index(drop=True)

    @staticmethod
    def _finalize_signal_history(frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame.copy()
        frame["signal_date"] = pd.to_datetime(frame["signal_date"])
        return frame.sort_values("signal_date").reset_index(drop=True)

    @staticmethod
    def _finalize_trend_history(frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame.copy()
        frame["trend_date"] = pd.to_datetime(frame["trend_date"])
        return frame.sort_values("trend_date").reset_index(drop=True)

    @staticmethod
    def _finalize_relative_value(frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame.copy()
        frame["rv_date"] = pd.to_datetime(frame["rv_date"])
        return frame.sort_values("rv_date").reset_index(drop=True)


def demo_commodities() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"symbol": "ZC", "label": "Corn", "description": "Corn Futures", "group_name": "Grains", "factor": 1.0},
            {"symbol": "ZW", "label": "Wheat", "description": "Chicago Wheat Futures", "group_name": "Grains", "factor": 1.0},
            {"symbol": "ZM", "label": "Soy Meal", "description": "Soybean Meal Futures", "group_name": "Oilseeds", "factor": 1.0},
            {"symbol": "SB", "label": "Sugar", "description": "Raw Sugar No. 11", "group_name": "Softs", "factor": 1.0},
            {"symbol": "CC", "label": "Cocoa", "description": "Cocoa Futures", "group_name": "Softs", "factor": 1.0},
            {"symbol": "LBR", "label": "Lumber", "description": "Lumber Futures", "group_name": "Industrials", "factor": 1.0},
        ]
    )


def demo_forward_curve(symbol: str) -> pd.DataFrame:
    base_map = {"ZC": 445, "ZW": 590, "ZM": 358, "SB": 22, "CC": 4900, "LBR": 610}
    slope_map = {"ZC": -2.5, "ZW": 1.7, "ZM": -1.0, "SB": 0.15, "CC": -18, "LBR": 4.2}
    base = base_map.get(symbol, 100)
    slope = slope_map.get(symbol, 0.5)
    as_of = pd.Timestamp(date.today())
    contracts = pd.date_range(as_of + pd.offsets.MonthBegin(1), periods=12, freq="MS")
    tenor = np.arange(1, len(contracts) + 1)
    seasonality = np.sin(tenor / 2.2) * abs(slope) * 1.8
    prices = base + slope * tenor + seasonality
    ranks = np.clip(50 + (prices.mean() - prices) / np.std(prices) * 18, 1, 99)
    return pd.DataFrame(
        {
            "as_of_date": as_of,
            "contract_date": contracts,
            "contract_code": [f"{symbol}{dt.strftime('%b%y').upper()}" for dt in contracts],
            "price": np.round(prices, 2),
            "percentile_rank": np.round(ranks, 1),
            "signal_strength": np.where(ranks < 20, 1, np.where(ranks > 80, -1, 0)),
            "tenor_months": tenor,
        }
    )


def demo_signal_history(symbol: str) -> pd.DataFrame:
    rng = _rng(symbol, "signals")
    dates = pd.date_range(date.today() - timedelta(days=360), periods=18, freq="20D")
    current = rng.integers(0, 4, len(dates))
    previous = np.maximum(current - rng.integers(0, 2, len(dates)), 0)
    buy = (current > previous).astype(int)
    close = 100 + np.cumsum(rng.normal(0.0, 1.0, len(dates)))
    return pd.DataFrame(
        {
            "signal_date": dates,
            "buy_signal": buy,
            "current_signal": current,
            "previous_signal": previous,
            "close_price": np.round(close, 2),
        }
    )


def demo_trend_history(symbol: str) -> pd.DataFrame:
    rng = _rng(symbol, "trend")
    dates = pd.date_range(date.today() - timedelta(days=364), periods=252, freq="B")
    close = 100 + np.cumsum(rng.normal(0.04, 1.15, len(dates)))
    ema_fast = pd.Series(close).ewm(span=3).mean()
    ema_medium = pd.Series(close).ewm(span=10).mean()
    ema_slow = pd.Series(close).ewm(span=26).mean()
    short = np.where(ema_fast > ema_medium, "Bullish", "Bearish")
    long = np.where(ema_medium > ema_slow, "Bullish", "Bearish")
    score = np.where(short == "Bullish", 1, -1) + np.where(long == "Bullish", 1, -1)
    overall = np.select([score >= 2, score <= -2], ["Strong Uptrend", "Strong Downtrend"], default="Neutral")
    return pd.DataFrame(
        {
            "trend_date": dates,
            "close": np.round(close, 2),
            "short_term_trend": short,
            "long_term_trend": long,
            "total_score": score,
            "overall_trend": overall,
            "ema_fast": np.round(ema_fast, 2),
            "ema_medium": np.round(ema_medium, 2),
            "ema_slow": np.round(ema_slow, 2),
        }
    )


def demo_relative_value_history(symbol: str) -> pd.DataFrame:
    rng = _rng(symbol, "rv")
    dates = pd.date_range(date.today() - timedelta(days=364), periods=180, freq="B")
    close = 100 + np.cumsum(rng.normal(0.02, 0.75, len(dates)))
    zscore = (close - close.mean()) / close.std()
    rank = np.clip(50 + zscore * 22, 1, 99)
    signal = np.where(rank < 20, 1, np.where(rank > 80, -1, 0))
    target = np.where(signal == 1, "Accumulation", np.where(signal == -1, "Distribution", "Carry"))
    return pd.DataFrame(
        {
            "rv_date": dates,
            "contract_close": np.round(close, 2),
            "percentile_rank": np.round(rank, 1),
            "percentile_signal": signal,
            "target": target,
        }
    )


def _rng(symbol: str, salt: str) -> np.random.Generator:
    digest = hashlib.sha256(f"{symbol}:{salt}".encode("utf-8")).hexdigest()
    seed = int(digest[:8], 16)
    return np.random.default_rng(seed)


def connect_repository() -> CommodityRepository:
    connection_string = os.getenv("DATABASE_URL")
    return CommodityRepository(WarehouseClient(connection_string))
