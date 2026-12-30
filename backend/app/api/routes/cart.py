"""The shopping cart of the signed-in customer."""

from fastapi import APIRouter

from app.api.deps import CartServiceDep ,CurrentCustomer
from app.core.errors import ErrorResponse
from app.schemas.cart import CartOut

router =APIRouter(
    prefix="/cart",
    tags=["cart"],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)

@router.get("")
async def get_cart(customer: CurrentCustomer, service: CartServiceDep) -> CartOut:
    # The customer comes from the token, so nobody can ask for another person's cart.
    return await service.get_cart(customer.id)