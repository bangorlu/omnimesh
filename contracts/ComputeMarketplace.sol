// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title ComputeMarketplace
 * @notice On-chain marketplace for buying and selling compute resources
 */
contract ComputeMarketplace {
    struct Listing {
        address provider;
        uint256 pricePerGpuHour; // OMNI tokens per GPU-hour
        uint256 gpuCount;
        uint256 gpuMemoryMb;
        string gpuType;
        string region;
        bool isActive;
        uint256 createdAt;
    }

    struct Order {
        address buyer;
        uint256 listingId;
        uint256 gpuHours;
        uint256 totalPrice;
        uint256 createdAt;
        bool isFulfilled;
    }

    address public immutable omniToken;
    address public owner;
    uint256 public platformFeeBps = 250; // 2.5%

    uint256 public nextListingId;
    uint256 public nextOrderId;

    mapping(uint256 => Listing) public listings;
    mapping(uint256 => Order) public orders;

    event ListingCreated(uint256 indexed listingId, address indexed provider, uint256 pricePerGpuHour);
    event OrderCreated(uint256 indexed orderId, address indexed buyer, uint256 listingId, uint256 totalPrice);
    event OrderFulfilled(uint256 indexed orderId);

    constructor(address _omniToken) {
        omniToken = _omniToken;
        owner = msg.sender;
    }

    function createListing(
        uint256 pricePerGpuHour,
        uint256 gpuCount,
        uint256 gpuMemoryMb,
        string calldata gpuType,
        string calldata region
    ) external returns (uint256) {
        uint256 listingId = nextListingId++;
        listings[listingId] = Listing({
            provider: msg.sender,
            pricePerGpuHour: pricePerGpuHour,
            gpuCount: gpuCount,
            gpuMemoryMb: gpuMemoryMb,
            gpuType: gpuType,
            region: region,
            isActive: true,
            createdAt: block.timestamp
        });
        emit ListingCreated(listingId, msg.sender, pricePerGpuHour);
        return listingId;
    }

    function createOrder(uint256 listingId, uint256 gpuHours) external returns (uint256) {
        Listing storage listing = listings[listingId];
        require(listing.isActive, "Listing not active");

        uint256 totalPrice = listing.pricePerGpuHour * gpuHours * listing.gpuCount;
        uint256 fee = (totalPrice * platformFeeBps) / 10000;
        uint256 payment = totalPrice + fee;

        uint256 orderId = nextOrderId++;
        orders[orderId] = Order({
            buyer: msg.sender,
            listingId: listingId,
            gpuHours: gpuHours,
            totalPrice: payment,
            createdAt: block.timestamp,
            isFulfilled: false
        });

        emit OrderCreated(orderId, msg.sender, listingId, payment);
        return orderId;
    }

    function fulfillOrder(uint256 orderId) external {
        Order storage order = orders[orderId];
        require(!order.isFulfilled, "Already fulfilled");
        order.isFulfilled = true;
        emit OrderFulfilled(orderId);
    }

    function getListing(uint256 listingId) external view returns (Listing memory) {
        return listings[listingId];
    }

    function getOrder(uint256 orderId) external view returns (Order memory) {
        return orders[orderId];
    }
}
