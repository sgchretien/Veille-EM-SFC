from fastapi import HTTPException, Request, params

from mistralai_capabilities.apps.tokens import token_from


def require_caller(request: Request) -> None:
    if token_from(request.headers) is None:
        raise HTTPException(status_code=401, detail="Authentication required")


dependencies: tuple[params.Depends, ...] = (params.Depends(require_caller),)
