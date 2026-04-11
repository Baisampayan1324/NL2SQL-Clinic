"""Build the Vanna 2.0 agent for the clinic NL2SQL application."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pandas import DataFrame
import plotly.graph_objects as go

from vanna import Agent, AgentConfig
from vanna.integrations.openai import OpenAILlmService
from vanna.core.registry import ToolRegistry
from vanna.core.tool import Tool, ToolCall, ToolContext, ToolRejection, ToolResult
from vanna.core.user import RequestContext, User, UserResolver
from vanna.integrations.local.agent_memory import DemoAgentMemory
from vanna.integrations.sqlite import SqliteRunner
from vanna.tools import RunSqlTool, VisualizeDataTool
from vanna.tools.agent_memory import SearchSavedCorrectToolUsesTool

from seed_memory import seed_demo_agent_memory

logger = logging.getLogger(__name__)


BLOCKED_KEYWORDS = (
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "exec",
    "truncate",
    "grant",
    "revoke",
    "shutdown",
)
BLOCKED_SYSTEM_TABLES = ("sqlite_master", "sqlite_sequence")


@dataclass(slots=True)
class QueryTrace:
    """Stores the latest successful SQL query execution details."""

    sql_query: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    row_count: int = 0
    message: str = ""
    chart: dict[str, Any] | None = None
    chart_type: str = "none"
    error: str | None = None


class ClinicUserResolver(UserResolver):
    """Resolve every request to the default clinic user."""

    async def resolve_user(self, request_context: RequestContext) -> User:
        """Return the default user for all incoming requests."""
        return User(
            id="clinic-user",
            username="clinic_user",
            email="clinic@example.com",
            group_memberships=["user"],
        )


def validate_sql(sql: str) -> tuple[bool, str]:
    """Validate SQL before execution."""
    normalized = sql.strip()
    if not normalized:
        return False, "SQL query is empty."

    if ";" in normalized[:-1]:
        return False, "Only a single SQL statement is allowed."

    stripped = normalized.rstrip(";").strip()
    lowered = stripped.lower()

    if not (lowered.startswith("select") or lowered.startswith("with")):
        return False, "Only SELECT statements are allowed."

    if any(keyword in lowered for keyword in BLOCKED_KEYWORDS):
        return False, "The query contains a blocked keyword."

    if any(table in lowered for table in BLOCKED_SYSTEM_TABLES):
        return False, "System tables are not accessible."

    return True, ""


class RecordingToolRegistry(ToolRegistry):
    """Tool registry that records SQL execution details and enforces validation."""

    def __init__(self) -> None:
        super().__init__()
        self.trace = QueryTrace()
        self._pending_sql: str = ""

    async def transform_args(
        self,
        tool: Tool[Any],
        args: Any,
        user: User,
        context: ToolContext,
    ) -> Any | ToolRejection:
        """Validate and record SQL arguments before tool execution."""
        if tool.name == "run_sql" and hasattr(args, "sql"):
            sql = str(getattr(args, "sql", ""))
            self._pending_sql = sql
            context.metadata["last_sql"] = sql

            is_valid, reason = validate_sql(sql)
            if not is_valid:
                return ToolRejection(reason=reason)
        return await super().transform_args(tool, args, user, context)

    async def execute(self, tool_call: ToolCall, context: ToolContext) -> ToolResult:
        """Execute a tool call and capture SQL result metadata."""
        result = await super().execute(tool_call, context)

        if tool_call.name == "run_sql":
            sql = self._pending_sql or str(tool_call.arguments.get("sql", ""))
            self.trace.sql_query = sql
            self.trace.message = result.result_for_llm
            self.trace.error = result.error
            self.trace.chart = None
            self.trace.chart_type = "none"

            metadata = result.metadata or {}
            self.trace.row_count = int(metadata.get("row_count", len(metadata.get("results", []))))
            self.trace.columns = list(metadata.get("columns", []))

            raw_rows = metadata.get("results", [])
            if isinstance(raw_rows, list):
                self.trace.rows = [
                    list(row.values()) if isinstance(row, dict) else list(row)
                    for row in raw_rows
                ]
            else:
                self.trace.rows = []

            self._pending_sql = ""

        return result


@dataclass(slots=True)
class ClinicRuntime:
    """Container for the initialized clinic agent components."""

    agent: Agent
    memory: DemoAgentMemory
    registry: RecordingToolRegistry
    database_path: Path


async def build_clinic_runtime() -> ClinicRuntime:
    """Create the clinic agent, tools, and seeded memory."""
    load_dotenv()

    database_path = Path(os.getenv("DATABASE_PATH", "./clinic.db")).expanduser().resolve()
    if not database_path.exists():
        raise FileNotFoundError(
            f"Database not found at {database_path}. Run setup_database.py first."
        )

    memory = await seed_demo_agent_memory(DemoAgentMemory(max_items=1_000))
    registry = RecordingToolRegistry()

    sqlite_runner = SqliteRunner(database_path=str(database_path))
    registry.register_local_tool(RunSqlTool(sql_runner=sqlite_runner), access_groups=["user"])
    registry.register_local_tool(VisualizeDataTool(), access_groups=["user"])
    # SaveQuestionToolArgsTool removed — Groq generates malformed XML-style function calls
    # when the tool schema is complex, causing HTTP 400. Memory is pre-seeded at startup.
    registry.register_local_tool(SearchSavedCorrectToolUsesTool(), access_groups=["user"])

    llm = OpenAILlmService(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        api_key=os.getenv("GROQ_API_KEY"),
        base_url="https://api.groq.com/openai/v1",
    )

    agent = Agent(
        llm_service=llm,
        tool_registry=registry,
        user_resolver=ClinicUserResolver(),
        agent_memory=memory,
        config=AgentConfig(
            stream_responses=False,
            include_thinking_indicators=False,
        ),
    )

    return ClinicRuntime(agent=agent, memory=memory, registry=registry, database_path=database_path)


def build_chart_payload(columns: list[str], rows: list[list[Any]]) -> tuple[dict[str, Any], str]:
    """Build a Plotly-compatible chart payload from tabular results with smart chart type selection."""
    if not columns or not rows:
        return {"data": [], "layout": {}}, "none"

    df = DataFrame(rows, columns=columns)
    if df.empty:
        return {"data": [], "layout": {}}, "none"

    # Detect query intent from column names
    col_lower = [c.lower() for c in columns]
    
    # Revenue/financial queries
    is_revenue = any(kw in str(col_lower) for kw in ['revenue', 'total_amount', 'total_spending', 'paid'])
    is_doctor = any(kw in str(col_lower) for kw in ['doctor', 'name', 'specialization', 'department'])
    is_count = any(kw in str(col_lower) for kw in ['count', 'number', 'total_patients', 'appointment_count'])
    is_trend = any(kw in str(col_lower) for kw in ['month', 'date', 'year', '2024', '2025', 'month'])
    is_city = 'city' in col_lower
    is_distribution = len(df) > 5 and len(columns) == 2
    
    numeric_columns = list(df.select_dtypes(include="number").columns)
    string_columns = list(df.select_dtypes(include="object").columns)

    # Smart chart selection based on data characteristics
    
    # 1. Revenue by Doctor/Month → Bar Chart
    if len(df.columns) >= 2 and numeric_columns and (is_revenue or is_doctor):
        x_column = columns[0]
        y_column = numeric_columns[0]
        
        fig = go.Figure(
            data=[go.Bar(
                x=df[x_column].tolist(),
                y=df[y_column].tolist(),
                name=y_column,
                marker=dict(color='#0f9d58')
            )]
        )
        fig.update_layout(
            title=f"{y_column.replace('_', ' ').title()} by {x_column.replace('_', ' ').title()}",
            xaxis_title=x_column.replace('_', ' ').title(),
            yaxis_title=y_column.replace('_', ' ').title(),
            template='plotly_white',
            showlegend=False
        )
        return fig.to_dict(), "bar"
    
    # 2. Time series / Trends → Line Chart
    if is_trend and len(numeric_columns) > 0:
        x_column = columns[0]
        y_column = numeric_columns[0]
        
        fig = go.Figure(
            data=[go.Scatter(
                x=df[x_column].tolist(),
                y=df[y_column].tolist(),
                mode='lines+markers',
                name=y_column,
                line=dict(color='#0f9d58', width=3),
                marker=dict(size=8)
            )]
        )
        fig.update_layout(
            title=f"{y_column.replace('_', ' ').title()} Trend",
            xaxis_title=x_column.replace('_', ' ').title(),
            yaxis_title=y_column.replace('_', ' ').title(),
            template='plotly_white',
            showlegend=False,
            hovermode='x unified'
        )
        return fig.to_dict(), "line"
    
    # 3. Distribution / Pie Chart (for percentages, city distribution, etc.)
    if is_distribution and is_city and len(numeric_columns) > 0:
        labels = df[columns[0]].tolist()
        values = df[numeric_columns[0]].tolist()
        
        fig = go.Figure(
            data=[go.Pie(
                labels=labels,
                values=values,
                marker=dict(colors=['#0f9d58', '#d32f2f', '#ff9800', '#2196f3', '#9c27b0', '#00bcd4'][:len(labels)])
            )]
        )
        fig.update_layout(
            title=f"{columns[0].replace('_', ' ').title()} Distribution",
            template='plotly_white'
        )
        return fig.to_dict(), "pie"
    
    # 4. Comparison Bar Chart (generic 2+ column case)
    if len(df.columns) >= 2 and numeric_columns:
        x_column = columns[0]
        y_column = numeric_columns[0]
        
        # Use alternating colors for variety
        colors = ['#0f9d58' if i % 2 == 0 else '#1976d2' for i in range(len(df))]
        
        fig = go.Figure(
            data=[go.Bar(
                x=df[x_column].tolist(),
                y=df[y_column].tolist(),
                name=y_column,
                marker=dict(color=colors)
            )]
        )
        fig.update_layout(
            title=f"{y_column.replace('_', ' ').title()} by {x_column.replace('_', ' ').title()}",
            xaxis_title=x_column.replace('_', ' ').title(),
            yaxis_title=y_column.replace('_', ' ').title(),
            template='plotly_white',
            showlegend=False
        )
        return fig.to_dict(), "bar"
    
    # 5. Scatter Plot (for correlations with 2+ numeric columns)
    if len(numeric_columns) >= 2:
        x_column = numeric_columns[0]
        y_column = numeric_columns[1]
        
        fig = go.Figure(
            data=[go.Scatter(
                x=df[x_column].tolist(),
                y=df[y_column].tolist(),
                mode='markers',
                marker=dict(size=10, color='#0f9d58', opacity=0.6),
                text=[str(row) for row in zip(*[df[col].tolist() for col in columns])],
                hovertemplate='<br>'.join([f'{col}: %{{text}}' for col in columns]) + '<extra></extra>'
            )]
        )
        fig.update_layout(
            title=f"{y_column.replace('_', ' ').title()} vs {x_column.replace('_', ' ').title()}",
            xaxis_title=x_column.replace('_', ' ').title(),
            yaxis_title=y_column.replace('_', ' ').title(),
            template='plotly_white',
            showlegend=False
        )
        return fig.to_dict(), "scatter"

    # 6. Default: Table visualization
    fig = go.Figure(
        data=[go.Table(
            header=dict(
                values=['<b>' + col + '</b>' for col in columns],
                fill_color='#0f9d58',
                align='left',
                font=dict(color='white', size=12)
            ),
            cells=dict(
                values=[df[column].tolist() for column in columns],
                fill_color='#f5f5f5',
                align='left',
                font=dict(size=11),
                height=25
            )
        )]
    )
    fig.update_layout(
        title="Query Results",
        template='plotly_white'
    )
    return fig.to_dict(), "table"


def extract_message(components: list[Any]) -> str:
    """Extract the best available text message from Agent UI components."""
    for component in reversed(components):
        for attribute_path in (
            ("simple_component", "text"),
            ("rich_component", "content"),
            ("content",),
            ("text",),
        ):
            current: Any = component
            for attribute in attribute_path:
                current = getattr(current, attribute, None)
                if current is None:
                    break
            if isinstance(current, str) and current.strip():
                return current.strip()
    return ""
