// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./LearningToken.sol";

/// @title TokenFactory - deploys new ERC-20 learning tokens
contract TokenFactory {
    struct TokenInfo {
        address tokenAddress;
        string name;
        string symbol;
        uint256 totalSupply;
        address creator;
        uint256 createdAt;
    }

    TokenInfo[] public tokens;
    mapping(address => address[]) public creatorTokens;

    event TokenCreated(
        address indexed tokenAddress,
        string name,
        string symbol,
        uint256 totalSupply,
        address indexed creator
    );

    function createToken(
        string memory name,
        string memory symbol,
        uint256 initialSupply,
        uint8 decimals_
    ) external returns (address) {
        LearningToken token = new LearningToken(name, symbol, initialSupply, decimals_);
        token.transferOwnership(msg.sender);

        tokens.push(TokenInfo({
            tokenAddress: address(token),
            name: name,
            symbol: symbol,
            totalSupply: initialSupply * 10 ** decimals_,
            creator: msg.sender,
            createdAt: block.timestamp
        }));
        creatorTokens[msg.sender].push(address(token));

        emit TokenCreated(address(token), name, symbol, initialSupply * 10 ** decimals_, msg.sender);
        return address(token);
    }

    function getTokenCount() external view returns (uint256) {
        return tokens.length;
    }

    function getAllTokens() external view returns (TokenInfo[] memory) {
        return tokens;
    }
}
