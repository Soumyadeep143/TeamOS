import logging
from fastapi import APIRouter, Depends, HTTPException, status
from app.core.auth import WorkspaceContext, get_workspace
from app.schemas.ai import AIRunRequest
from app.services.ai_engine_client import ai_engine_client
from app.services.graph_service import GraphService
from app.services.notification_service import NotificationService
from app.websocket import manager

logger = logging.getLogger("teamos.api.ai")
logger.setLevel(logging.INFO)

router = APIRouter(prefix="/ai", tags=["ai"])
graph_service = GraphService()
notification_service = NotificationService()


@router.post("/run")
async def run_ai(request: AIRunRequest, context: WorkspaceContext = Depends(get_workspace)):
    """Launches a Browser Use research agent for the caller's workspace (FR-15 to FR-18)."""
    logger.info("Running AI agent for prompt: %s (workspace=%s)", request.prompt, context.workspace_id)
    try:
        await manager.broadcast_all(context.workspace_id, "AI_STARTED", {"prompt": request.prompt})
        result = await ai_engine_client.run_prompt(request.prompt)

        if result.get("status") == "completed":
            notification = notification_service.create_notification(
                context.workspace_id,
                "ai_completed",
                f"AI research finished for: '{request.prompt}'",
                data=result,
            )
            await manager.broadcast_all(context.workspace_id, "AI_COMPLETED", notification)
        else:
            await manager.broadcast_all(context.workspace_id, "AI_FAILED", result)

        return result
    except Exception as e:
        logger.exception("AI run failed for prompt: %s", request.prompt)
        await manager.broadcast_all(
            context.workspace_id, "AI_FAILED", {"prompt": request.prompt, "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The AI engine run failed: {str(e)}",
        )


@router.post("/knowledge-graph")
def knowledge_graph(context: WorkspaceContext = Depends(get_workspace)):
    return graph_service.build_graph(context.workspace_id)
